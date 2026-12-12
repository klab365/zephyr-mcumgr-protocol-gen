# Zephyr MCUmgr Protocol Generator

A Zephyr module and small code generator for declaring custom MCUmgr/SMP protocol identifiers in YAML and keeping their request/response payload definitions in CDDL.

This project generates protocol IDs and CDDL-based payload codecs; it does **not** implement your command handlers or application logic. For the end-to-end workflow—including manifest syntax, CDDL payloads, code generation, and handler implementation—see the [protocol definition and implementation guide](docs/guideline.md).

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

## Example and development

`examples/basic` targets the BBC micro:bit v2 (`bbc_microbit_v2`, Nordic nRF52833). It registers group 66: command 0 reads firmware/uptime; command 1 updates an `enabled` flag. MCUmgr's framed UART transport uses the board's `uart0`. The CDDL schema generates the payload structs plus Zcbor CBOR encoders/decoders during CMake configuration.

The example uses a West workspace whose dependencies live in `examples/_deps/`. With Python, West, CMake, Ninja, and a Zephyr SDK installed, initialize/update it from the repository root, then install the Python/Zcbor requirements:

```sh
python -m pip install west
cd examples
python -m west init -l basic   # first time only
python -m west update
cd ..
python -m pip install -r requirements-dev.txt
```

Then configure and generate without compiling firmware. Run West from the workspace directory (`examples/`):

```sh
cd examples
python -m west build -b bbc_microbit_v2 basic -d basic/build -p auto --cmake-only
cd ..
```

`mise` is optional: `mise run west-update`, `mise run generate`, and `mise run test` are convenience aliases for common development tasks. The module itself does not require `mise`; a consuming application uses its existing Zephyr/West setup and calls `mcumgr_generate()` from CMake.

For HIL testing, install the development requirements and run pytest with a connected board:

```sh
python -m pip install -r requirements-dev.txt
MCUMGR_HIL=1 MCUMGR_UART_PORT=/dev/ttyACM0 python -m pytest -s -v tests/test_mcumgr_hil.py
```

The test builds and flashes the connected micro:bit v2, then exercises the custom group over SMP/UART. See [`examples/basic/README.md`](examples/basic/README.md) for more example-specific build and test details, and [`docs/guideline.md`](docs/guideline.md) for the manifest, CDDL, and handler workflow.

## Unit tests

```sh
python -m pip install -r requirements.txt
python -m pytest -s -v tests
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
