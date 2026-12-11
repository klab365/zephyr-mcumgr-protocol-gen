# Zephyr MCUmgr Protocol Generator

A Zephyr module and small code generator for declaring custom MCUmgr/SMP protocol identifiers in YAML and keeping their request/response payload definitions in CDDL.

## Scope and stability

The generator validates a manifest and its CDDL rule references, then emits a C header containing group IDs, command IDs, and SMP request opcodes (`read` = 0, `write` = 2). During Zephyr CMake configuration, Zcbor generates typed payload structs and CBOR encoders/decoders from the CDDL schema. The example implements and registers custom MCUmgr read and write handlers; command business logic is application code. SMP has no separate `write_read` request opcode.

For the 1.0.x line, the supported public interfaces are the YAML manifest fields and constraints documented below, the generated ID macros, and the CMake function `mcumgr_generate(<manifest> [DOCS_OUTPUT_FILE <file>])`. Changes to those interfaces or generated macro naming are breaking changes. The generator validates references to top-level CDDL rules; it is not a complete CDDL parser. Full schema syntax and Zcbor code-generation compatibility are checked when the CMake integration invokes Zcbor.

The CI compatibility matrix covers Zephyr v3.7.0 and v4.5.0. The example currently pins Zcbor 0.9.3 (`requirements-dev.txt`). Other Zephyr and Zcbor versions are not part of the tested compatibility guarantee.

## Manifest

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
```

Every command has an 8-bit command ID and names request/response rules present in the referenced CDDL file. Group IDs are 16-bit. Names must be C identifiers; duplicate IDs and missing CDDL rules are rejected.

## Use in a Zephyr application

This repository is already structured as a Zephyr module (`zephyr/module.yml`). To use it from an application, make the repository available in the West workspace **or** point `ZEPHYR_EXTRA_MODULES` at its checkout; these are alternative ways to expose the module to Zephyr.

In this repository's example, the app and module are in the same checkout, so `examples/basic/CMakeLists.txt` adds the repository root directly:

```cmake
list(APPEND ZEPHYR_EXTRA_MODULES "${CMAKE_CURRENT_LIST_DIR}/../..")
```

For a separate application, you can instead add this repository as a project in the application's `west.yml` and run `west update`:

```yaml
manifest:
  remotes:
    - name: klab365
      url-base: https://github.com/klab365
  projects:
    - name: zephyr-mcumgr-protocol-gen
      remote: klab365
      revision: v0.3.1 # Replace with v1.0.0 when that release is published.
      path: modules/zephyr-mcumgr-protocol-gen
```

Alternatively, set `ZEPHYR_EXTRA_MODULES` to the module checkout before `find_package(Zephyr ...)` in the app's `CMakeLists.txt`.

Once Zephyr has found the module, call the generator from the app's `CMakeLists.txt`:

```cmake
mcumgr_generate(protocol/protocol.yml)
```

The single manifest argument drives generation of the MCUmgr ID header, typed payload structs plus Zcbor encoders/decoders, and Markdown/AsciiDoc protocol references. By default, both documentation formats are written under `${CMAKE_CURRENT_BINARY_DIR}/generated/docs/`. To generate one format at a specific path, pass `DOCS_OUTPUT_FILE`; its extension (`.md` or `.adoc`) selects the format:

```cmake
mcumgr_generate(protocol/protocol.yml DOCS_OUTPUT_FILE "docs/protocol.adoc")
```

Relative `DOCS_OUTPUT_FILE` paths are resolved from the application source directory. CDDL entry types are collected from each command's `request` and `response` fields, so they don't need to be repeated in CMake.

Standalone generation:

```sh
python scripts/mcumgr_gen.py examples/basic/protocol/protocol.yml \
  --output /tmp/protocol_ids.h

python scripts/mcumgr_gen.py examples/basic/protocol/protocol.yml \
  --output docs/protocol.md

python scripts/mcumgr_gen.py examples/basic/protocol/protocol.yml \
  --output docs/protocol.adoc
```

The documentation exports list protocol groups, command IDs, and SMP operations, then include the full CDDL definition for every request and response. This makes the CBOR field keys and their types visible in the generated reference.

## Example

`examples/basic` targets the BBC micro:bit v2 (`bbc_microbit_v2`, Nordic nRF52833). It registers group 66: command 0 reads firmware/uptime; command 1 updates an `enabled` flag. MCUmgr's framed UART transport uses the board's `uart0`. The CDDL schema generates the payload structs plus Zcbor CBOR encoders/decoders during CMake configuration.

```sh
mise run west-update
MCUMGR_UART_PORT=/dev/cu.usbmodem1302 mise run test-hil
```

`test-hil` builds and flashes the connected micro:bit v2, then exercises the custom group over SMP/UART. The HIL client uses `smpclient[serial]` for the SMP transport, framing, and CBOR handling; group 66's typed request/response models are project-specific. `mise run test-native-sim` builds and runs the same UART read/write checks on Zephyr `native_sim` (Linux only, no board required). `mise run test` runs unit tests; `mise run generate` generates the ID header and typed CDDL code during CMake configuration. West dependencies are kept in `examples/_deps/`.

See [`examples/basic/README.md`](examples/basic/README.md) for building from an existing West workspace.

## Tests

```sh
mise run test
```

## License

This project is licensed under the [MIT License](LICENSE).

## Releasing

Before publishing a release:

- Confirm the public API and supported-version policy above match the code and CI matrix.
- Run CI from a clean checkout, including both Zephyr matrix entries and `native_sim` tests.
- Review `CHANGELOG.md` and `.release-please-manifest.json`; use Release Please to prepare the release version and tag.
- After publishing 1.0.0, update the West example revision above to `v1.0.0`.
- Verify the release contains only source and documentation, not generated build output or local configuration.
- Publish release notes with compatibility constraints and breaking changes.
- Ensure the repository license is present and compatible with included examples and dependencies.
