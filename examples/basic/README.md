# MCUmgr protocol generator + UART handler example

West checks out Zephyr and its imported modules under this example workspace's
`_deps/` directory. Targets the BBC micro:bit v2 (`bbc_microbit_v2`, Nordic
nRF52833). It registers a custom MCUmgr group (ID 66): read command 0 returns
firmware, uptime, and the current `enabled` flag; write command 1 changes that
flag. Zephyr's MCUmgr UART transport handles SMP framing. The CDDL schema
also generates typed C payload structs and CBOR encoders/decoders through
Zcbor, so handlers don't duplicate map-key strings.

## Build, flash, and test

From the repository root, initialize/update the example workspace once, install the test dependencies, then run the hardware test (with the micro:bit connected):

```sh
python -m pip install west
cd examples
python -m west init -l basic   # first time only
python -m west update
cd ..
python -m pip install -r requirements-dev.txt
MCUMGR_HIL=1 MCUMGR_UART_PORT=/dev/ttyACM0 python -m pytest -s -v tests/test_mcumgr_hil.py
```

Replace `/dev/ttyACM0` with the serial device exposed by your debug probe. `mise` is optional; `mise run west-update` and `mise run test-hil` provide shortcuts for the workspace update and HIL test.

The `test-hil` pytest test builds the firmware, flashes the board, and tests
read/write/read over the SMP UART port. Override `MCUMGR_UART_PORT` with the
serial device exposed by your debug probe. The Python test client uses
[`smpclient`](https://pypi.org/project/smpclient/) for SMP serial framing,
CRC, CBOR serialization, and response parsing; group 66's typed request models
are defined in `tests/mcumgr_uart.py`.

For unit tests without hardware, install `requirements.txt` and run
`python -m pytest -s -v tests`. The equivalent convenience command is
`mise run test`. All project tests and MCUmgr test helpers are under the
repository's `tests/` directory.
