# MCUmgr protocol generator + UART handler example

West checks out Zephyr and its imported modules under this example workspace's
`_deps/` directory. Targets the BBC micro:bit v2 (`bbc_microbit_v2`, Nordic
nRF52833). It registers a custom MCUmgr group (ID 66): read command 0 returns
firmware, uptime, and the current `enabled` flag; write command 1 changes that
flag. Zephyr's MCUmgr UART transport handles SMP framing. The CDDL schema
also generates typed C payload structs and CBOR encoders/decoders through
Zcbor, so handlers don't duplicate map-key strings.

## Build, flash, and test

From the repository root, with the micro:bit connected:

```sh
mise run west-update
MCUMGR_UART_PORT=/dev/cu.usbmodem1302 mise run test-hil
```

The `test-hil` pytest test builds the firmware, flashes the board, and tests
read/write/read over the SMP UART port. Override `MCUMGR_UART_PORT` with the
serial device exposed by your debug probe. The Python test client uses
[`smpclient`](https://pypi.org/project/smpclient/) for SMP serial framing,
CRC, CBOR serialization, and response parsing; group 66's typed request models
are defined in `tests/mcumgr_uart.py`.

For unit tests without hardware, run `mise run test`. All project tests and
MCUmgr test helpers are under the repository's `tests/` directory.
