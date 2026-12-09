# Zephyr MCUmgr Protocol Generator

A Zephyr module and small code generator for declaring custom MCUmgr/SMP protocol identifiers in YAML and keeping their request/response payload definitions in CDDL.

## Current scope

The generator validates a manifest and its CDDL rule references, then emits a C header containing group IDs, command IDs, and SMP operation values. The example registers a real custom MCUmgr group with read and write handlers; payload CBOR encoding/decoding is handwritten for now (CDDL codec generation is not implemented). Supported operations are `read` (0), `write` (1), and `write_read` (2).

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

Add this repository as a west project or point `ZEPHYR_EXTRA_MODULES` at its checkout. Install the Python dependency (`python -m pip install -r requirements.txt`), then in the app's `CMakeLists.txt`:

```cmake
mcumgr_generate(protocol/protocol.yml)
```

The single manifest argument drives generation of the MCUmgr ID header and the typed payload structs plus Zcbor encoders/decoders. CDDL entry types are collected from each command's `request` and `response` fields, so they don't need to be repeated in CMake.

Standalone generation:

```sh
python scripts/mcumgr_gen.py examples/basic/protocol/protocol.yml \
  --output /tmp/protocol_ids.h
```

## Example

`examples/basic` targets the BBC micro:bit v2 (`bbc_microbit_v2`, Nordic nRF52833), matching `/Users/burak/Downloads/test-zephyr-mise`. It registers group 66: command 0 reads firmware/uptime; command 1 updates an `enabled` flag. MCUmgr's framed UART transport uses the board's `uart0`. The CDDL schema generates the payload structs plus Zcbor CBOR encoders/decoders during CMake configuration.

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
