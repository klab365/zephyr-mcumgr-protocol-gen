# Zephyr MCUmgr Protocol Generator

A small code-generation project for defining custom Zephyr MCUmgr/SMP commands from a declarative protocol manifest and CDDL payload schemas.

> **Status: early design / work in progress.** The generator and manifest format are not implemented yet. This repository starts with the intended scope so the design can be developed independently.

## Motivation

Custom MCUmgr groups currently require protocol identifiers, CBOR payload schemas, generated codecs, and C handler registration to be kept in sync manually. This project aims to make the protocol contract explicit and reduce that duplication.

## Proposed inputs

- **YAML manifest:** MCUmgr group IDs, command IDs, SMP operations, and references to request/response CDDL rules.
- **CDDL schema:** normative definitions of the CBOR payloads. A manifest can reference one schema containing multiple request and response rules.

Example manifest (proposed):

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

The CDDL rules named by `request` and `response` are the codec entry points; they need not be repeated in a separate `entry_types` list.

## Proposed generated outputs

- C macros for MCUmgr group IDs, command IDs, and SMP operations.
- zcbor C encoder/decoder source and headers for the referenced CDDL rules.
- All generated files placed in the build directory, not committed as source.

Application-specific command handlers and product behavior remain handwritten C code. The generator should not replace Zephyr's MCUmgr transports, BLE security, or MCUboot/DFU behavior.

## Intended integration

The project is intended to integrate with Zephyr's CMake build and the zcbor version selected by the Zephyr/NCS workspace. The exact manifest format, validation rules, generated API, and packaging approach are open design items.
