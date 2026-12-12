# MCUmgr protocol definition and implementation guide

This guide covers the complete flow: describing command IDs in YAML, defining CBOR payloads in CDDL, generating C code, and connecting generated code to Zephyr MCUmgr handlers. For installation, module integration, and the project overview, see the [repository README](../README.md).

The working example is in [`examples/basic/protocol/`](../examples/basic/protocol/) and its handler implementation is [`examples/basic/src/device_info.c`](../examples/basic/src/device_info.c).

### In short

1. Add group/command IDs and CDDL rule names to the YAML manifest.
2. Define each request and response payload in the referenced CDDL file.
3. Call `mcumgr_generate()` from the application's CMake file.
4. Implement and register the MCUmgr handlers in application code.

The generator creates IDs and payload codecs, but **does not** create handlers or business logic. Use the sections below for the details, or jump to [adding a command](#7-workflow-for-adding-a-command) and [troubleshooting](#6-troubleshooting).

### On this page

- [Inputs and generation flow](#1-input-files-and-generation-flow)
- [YAML manifest](#2-yaml-manifest-syntax)
- [CDDL payloads](#3-cddl-syntax-for-payloads)
- [Implementing handlers](#4-implementing-and-registering-an-mcumgr-handler)
- [Zephyr configuration](#5-zephyr-configuration)
- [Troubleshooting](#6-troubleshooting)
- [Adding a command](#7-workflow-for-adding-a-command)

## 1. Input files and generation flow

Keep the YAML manifest and CDDL schema together:

```text
protocol/
├── protocol.yml   # MCUmgr groups, command IDs, operations, CDDL rule references
└── protocol.cddl  # CBOR request/response payload definitions
```

Make the module available to Zephyr before configuring the application. The example in this repository does so with `ZEPHYR_EXTRA_MODULES`; a separate application can manage the repository as a West project. See the [repository README](../README.md#use-in-a-zephyr-application) for both options.

The app calls the module's CMake function from its `CMakeLists.txt`:

```cmake
mcumgr_generate(protocol/protocol.yml)
```

The argument is relative to the application's source directory. During CMake configuration, the function:

1. Validates the YAML manifest and checks that referenced CDDL entry-point names exist.
2. Generates a header containing MCUmgr group IDs, command IDs, and operation values.
3. Calls Zcbor to parse the CDDL schema and generate payload types plus encoders and decoders.
4. Generates Markdown and AsciiDoc protocol references.
5. Adds generated sources and include directories to the `app` target.

The Python generator's CDDL rule scan is deliberately limited: it recognizes rule definitions beginning on a line with a CDDL identifier followed by `=`. It verifies names and extracts their text for documentation; it does not validate CDDL grammar, references, or semantics. Zcbor is the authoritative CDDL parser during the full CMake generation flow. Standalone Python generation should therefore be treated as manifest/reference validation, not complete schema validation.

By default, both documentation files are written to `${CMAKE_CURRENT_BINARY_DIR}/generated/docs/` using the manifest basename (`protocol.md` and `protocol.adoc`). To generate only one format at a specific path, use `DOCS_OUTPUT_FILE`; the `.md` or `.adoc` suffix selects the format:

```cmake
mcumgr_generate(protocol/protocol.yml DOCS_OUTPUT_FILE "docs/protocol.adoc")
```

Relative `DOCS_OUTPUT_FILE` paths are resolved from the application source directory. The exports summarize protocol groups, command IDs, and SMP operations, and include the full CDDL definition for every request and response. This exposes the CBOR field keys and their types directly in the reference.

Generated artifacts are under the app's build directory; do not edit or commit them. For this repository's example, initialize/update the West workspace first (see [`examples/basic/README.md`](../examples/basic/README.md)), then run this from the repository root to configure Zephyr and generate code without compiling firmware:

```sh
cd examples
python -m west build -b bbc_microbit_v2 basic -d basic/build -p auto --cmake-only
cd ..
```

`zcbor` must be installed and available on `PATH`; the Python generator requires PyYAML. `mise run generate` is an optional shortcut for the same command, not a project requirement. Other applications should run their normal Zephyr CMake configuration/build; the `mcumgr_generate()` call performs generation as part of that configuration.

The Python script can be run directly to validate a manifest and generate only the ID header:

```sh
python scripts/mcumgr_gen.py examples/basic/protocol/protocol.yml \
  --output /tmp/protocol_ids.h
```

This direct command does **not** invoke Zcbor or generate payload code. Use the CMake function for the full generation flow.

## 2. YAML manifest syntax

Example manifest:

```yaml
schema: protocol.cddl

groups:
  device_info:
    id: 66
    commands:
      read:
        id: 0
        op: read
        request: device_info_request
        response: device_info_response
      configure:
        id: 1
        op: write
        request: configure_request
        response: configure_response
```

### Fields and constraints

- `schema` is a path to a CDDL file, relative to the YAML manifest.
- `groups` is a non-empty mapping of group names to group definitions.
- A group has an `id` and a non-empty `commands` mapping.
- A command has an `id`, `op`, `request`, and `response`.
- Group and command names must be C identifiers: start with an ASCII letter and contain only ASCII letters, digits, or underscores. They become parts of generated C macro names.
- Group IDs are integers from `0` through `65535`; each group ID must be unique.
- Command IDs are integers from `0` through `255`; command IDs must be unique within their group. YAML booleans are not accepted as integers.
- `op` must be `read` or `write`. These are incoming SMP request opcodes: `MGMT_OP_READ` is `0` and `MGMT_OP_WRITE` is `2` in Zephyr. SMP response opcodes (`1` for read response and `3` for write response) are generated by the MCUmgr stack, not selected by this manifest.
- `request` and `response` must each name a rule present in the referenced CDDL file. Each command must declare both, even if its request payload is empty.

The example generates macros such as:

```c
MCUMGR_GROUP_DEVICE_INFO_ID
MCUMGR_DEVICE_INFO_READ_ID
MCUMGR_DEVICE_INFO_READ_OP
```

Use an operation appropriate to the handler: `read` dispatches to an MCUmgr read handler and `write` to a write handler. SMP does not define a separate `write_read` request opcode. A group can register both callbacks for a command ID, but this manifest currently describes one request opcode per command. The generator records the opcode; it does not generate or register handlers.

## 3. CDDL syntax for payloads

CDDL (Concise Data Definition Language) describes the CBOR data model. The generator passes each request/response rule named in YAML to Zcbor as a top-level entry type.

Example matching the manifest above:

```cddl
device_info_request = {}
device_info_response = {
  "firmware" => tstr,
  "uptime_seconds" => uint,
  "enabled" => bool
}

configure_request = {
  "enabled" => bool
}
configure_response = {
  "success" => bool,
  "enabled" => bool
}
```

Each line of the form `rule_name = ...` defines a CDDL rule. The names referenced by YAML must match these rule names exactly. Use quoted text keys for CBOR map fields when generating the typed map structures used by this project.

Common CDDL types and forms:

| CDDL | Meaning |
|---|---|
| `uint` | Unsigned integer |
| `int` | Integer, positive or negative |
| `tstr` | UTF-8 text string |
| `bstr` | Byte string |
| `bool` | Boolean |
| `nil` | CBOR null |
| `{ "key" => type }` | Map with a required key |
| `{ "key" => type, ? "optional" => type }` | Map with an optional key |
| `type / other_type` | Alternative (union) type |
| `[type, other_type]` | Array with fixed-position elements |
| `[* type]` | Array with zero or more elements of a type |
| `[+ type]` | Array with one or more elements of a type |
| `1..100` | Integer range (inclusive) |
| `; comment` | Comment through the end of the line |

CDDL also supports reusable rules and references. For example:

```cddl
small_count = 0..100
status = 0 / 1 / 2
item = {
  "name" => tstr,
  "count" => small_count
}
items_response = [* item]
```

For example, an optional field and an array can be described as:

```cddl
settings_request = {
  ? "label" => tstr,
  "channels" => [* uint]
}
```

CDDL supports more features than this short reference. Consult RFC 8610 and Zcbor's documentation for the complete syntax and code-generation support. In particular, validate advanced CDDL constructs with the Zcbor version used by your build.

### Reusing a CDDL rule

A CDDL rule belongs to the schema, not to one command. Multiple commands—including commands in different groups—may reference the same request or response rule:

```yaml
groups:
  device_info:
    id: 66
    commands:
      read:
        id: 0
        op: read
        request: empty_request
        response: device_info_response
  diagnostics:
    id: 67
    commands:
      status:
        id: 0
        op: read
        request: empty_request
        response: status_response
```

Define the shared rule once in the CDDL schema:

```cddl
empty_request = {}
```

The generator deduplicates referenced CDDL entry types before invoking Zcbor, so `empty_request` is passed to code generation once and its decoder can be reused by both handlers. For an empty request, the generated decoder can be called without an output struct, as in the read-handler example above. Reuse a rule only when every command using it has the same payload shape and meaning.

Payload design considerations:

- Request and response rules describe the CBOR payloads, not the SMP header or MCUmgr group/command IDs.
- Keep request and response schemas explicit and compatible with the protocol clients that consume them.
- Changing a key, type, or required/optional status is a wire-protocol change; update firmware handlers and clients together.
- CDDL defines the payload shape, but does not implement business logic or MCUmgr handlers.

## 4. Implementing and registering an MCUmgr handler

Generated code supplies IDs and payload codecs. The application still implements the handler and registers its group with MCUmgr. The following shows the essential pattern for a custom-payload read command; the full example, including checked payload copying and a write command, is in [`device_info.c`](../examples/basic/src/device_info.c).

```c
#include <zephyr/kernel.h>
#include <zephyr/mgmt/mcumgr/mgmt/mgmt.h>
#include <zephyr/mgmt/mcumgr/mgmt/mgmt_defines.h>
#include <zephyr/mgmt/mcumgr/mgmt/handlers.h>
#include <zcbor_decode.h>
#include <zcbor_encode.h>

#include <string.h>

#include "protocol_decode.h"
#include "protocol_encode.h"
#include "protocol_ids.h"

static int append_encoded_payload(struct smp_streamer *stream, const uint8_t *payload,
                                 size_t payload_len)
{
    zcbor_state_t *writer = stream->writer->zs;
    size_t remaining = (size_t)(writer->payload_end - writer->payload_mut);

    if (payload_len > remaining) {
        return MGMT_ERR_EMSGSIZE;
    }

    memcpy(writer->payload_mut, payload, payload_len);
    writer->payload_mut += payload_len;
    stream->writer->nb->len = writer->payload_mut - stream->writer->nb->data;
    return MGMT_ERR_EOK;
}

static int device_info_read(struct smp_streamer *stream)
{
    const struct net_buf *request = stream->reader->nb;
    struct device_info_response response = {
        .firmware = {
            .value = (const uint8_t *)"example",
            .len = sizeof("example") - 1U,
        },
        .uptime_seconds = 0,
        .enabled = true,
    };
    uint8_t payload[64];
    size_t payload_len;

    /* Validate/decode the request according to the CDDL entry type. */
    if (cbor_decode_device_info_request(request->data, request->len,
                                        NULL, NULL) != ZCBOR_SUCCESS) {
        return MGMT_ERR_EINVAL;
    }

    if (cbor_encode_device_info_response(payload, sizeof(payload),
                                         &response, &payload_len) != ZCBOR_SUCCESS) {
        return MGMT_ERR_EMSGSIZE;
    }

    return append_encoded_payload(stream, payload, payload_len);
}

static const struct mgmt_handler handlers[] = {
    [MCUMGR_DEVICE_INFO_READ_ID] = {
        .mh_read = device_info_read,
        .mh_write = NULL,
    },
};

static struct mgmt_group group = {
    .mg_handlers = handlers,
    .mg_handlers_count = ARRAY_SIZE(handlers),
    .mg_group_id = MCUMGR_GROUP_DEVICE_INFO_ID,
    .custom_payload = true,
};

static void register_group(void)
{
    mgmt_register_group(&group);
}

MCUMGR_HANDLER_DEFINE(device_info, register_group);
```

The generated C type/function names depend on the manifest basename and CDDL rule names. The generated decode/encode headers provide functions such as `cbor_decode_device_info_request()` and `cbor_encode_device_info_response()`.

A write handler follows the same pattern, but decodes into a generated request struct, applies the change, and encodes a response:

```c
static bool device_enabled = true;

static int configure_write(struct smp_streamer *stream)
{
    const struct net_buf *request = stream->reader->nb;
    struct configure_request decoded_request;
    struct configure_response response;
    uint8_t payload[32];
    size_t payload_len;

    if (cbor_decode_configure_request(request->data, request->len,
                                     &decoded_request, NULL) != ZCBOR_SUCCESS) {
        return MGMT_ERR_EINVAL;
    }

    device_enabled = decoded_request.enabled;
    response.success = true;
    response.enabled = device_enabled;

    if (cbor_encode_configure_response(payload, sizeof(payload),
                                       &response, &payload_len) != ZCBOR_SUCCESS) {
        return MGMT_ERR_EMSGSIZE;
    }

    return append_encoded_payload(stream, payload, payload_len);
}
```

Register it at the `configure` command ID from the manifest:

```c
static const struct mgmt_handler handlers[] = {
    [MCUMGR_DEVICE_INFO_READ_ID] = {
        .mh_read = device_info_read,
    },
    [MCUMGR_DEVICE_INFO_CONFIGURE_ID] = {
        .mh_write = configure_write,
    },
};
```

This matches the `read` and `write` request opcodes declared in the example manifest. Every successful handler returns a response; the SMP layer sets the corresponding response opcode. Do not treat the generated opcode macro as a handler registration or implementation.

Implementation notes:

- Put each handler at the array index matching its command ID. Sparse command IDs create unused array entries; ensure the count covers the largest registered index.
- Set `.mg_group_id` to the generated group ID and `.mg_handlers_count` to the handler array size.
- Set `.custom_payload = true` when the handler consumes and produces the custom CBOR payload directly, as in this example.
- Register the group with `mgmt_register_group()` and arrange for registration during startup. `MCUMGR_HANDLER_DEFINE` is used by the example to run the registration function.
- Return an MCUmgr error code on failure. Check buffer capacity before appending encoded payload bytes.
- Add the relevant Zephyr configuration options for MCUmgr, the chosen transport, and Zcbor to the application's `prj.conf`. See [`examples/basic/prj.conf`](../examples/basic/prj.conf).

## 5. Zephyr configuration

The required Kconfig options depend on the MCUmgr transport and groups your application uses. The example's `prj.conf` enables MCUmgr, custom payload support, Zcbor, and UART transport. For another transport, use its corresponding Zephyr Kconfig options instead of copying the UART settings blindly. Use `west build -t menuconfig` or `west build -t guiconfig` to inspect available options in your Zephyr version.

Example options from this application:

```conf
CONFIG_MCUMGR=y
CONFIG_MCUMGR_MGMT_CUSTOM_PAYLOAD=y
CONFIG_ZCBOR=y
CONFIG_MCUMGR_TRANSPORT_UART=y
CONFIG_UART_MCUMGR=y
```

Other options in [`examples/basic/prj.conf`](../examples/basic/prj.conf) configure the OS group, serial support, buffers, and application-specific needs; they are not mandatory for every custom group.

## 6. Troubleshooting

- **`PyYAML is required`:** install the Python dependencies with `python -m pip install -r requirements.txt` in the environment used by the build.
- **Unknown CDDL rule:** check spelling and capitalization of the manifest's `request`/`response` names and verify that the rule is in the file named by `schema`.
- **Invalid manifest:** check YAML indentation, required fields, identifier spelling, ID ranges, duplicate IDs, and allowed `op` values.
- **`zcbor` not found:** install Zcbor and ensure its executable is on `PATH` when CMake configures the application.
- **Zcbor rejects the schema:** the Python generator checks that referenced rule names exist, but Zcbor parses the CDDL and enforces its own supported syntax and code-generation constraints. Check the CDDL and Zcbor version/output.
- **Generated headers are missing or stale:** rerun CMake configuration after editing the manifest or CDDL. For this repository's example, run `python -m west build -b bbc_microbit_v2 basic -d basic/build -p auto --cmake-only` from `examples/` (or use the optional `mise run generate` shortcut from the repository root). Do not edit generated build artifacts directly.
- **Module or CMake function not found:** verify Zephyr can discover the module and that `find_package(Zephyr ...)` is called after the module is made available.
- **Handler is not called:** check the group and command IDs, the SMP operation, handler array index/callback, registration, and relevant `CONFIG_*` options. Confirm the selected MCUmgr transport is enabled and running.

## 7. Workflow for adding a command

1. Choose an unused group ID and command ID.
2. Define the request and response payload rules in CDDL.
3. Add the command to YAML with the matching CDDL rule names and operation.
4. Reconfigure the Zephyr application to generate code and resolve any YAML, CDDL, or Zcbor errors. For this repository's example, use the CMake-only West command above; `mise run generate` is an optional shortcut.
5. Include the generated ID/codec headers and implement the handler.
6. Register the handler and group, configure the required Zephyr features, and add/update client code and tests.
7. Build and test the application. Generated code does not replace the handler, transport setup, or client implementation.

## References

- [Zephyr MCUmgr documentation](https://docs.zephyrproject.org/latest/services/device_mgmt/mcumgr.html)
- [Zephyr modules documentation](https://docs.zephyrproject.org/latest/develop/modules.html)
- [Zephyr MCUmgr source and APIs](https://github.com/zephyrproject-rtos/zephyr/tree/main/subsys/mgmt/mcumgr)
- [Zcbor repository and documentation](https://github.com/zephyrproject-rtos/zcbor)
- [RFC 8610: CDDL](https://www.rfc-editor.org/rfc/rfc8610)
