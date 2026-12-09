"""Opt-in hardware-in-the-loop build, flash, and MCUmgr UART test."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
sys.path.insert(0, str(ROOT / "tests"))
from mcumgr_uart import exercise_mcumgr  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("MCUMGR_HIL") != "1",
    reason="set MCUMGR_HIL=1 to build, flash, and test a connected micro:bit v2",
)


def test_build_flash_and_mcumgr_uart() -> None:
    port = os.environ.get("MCUMGR_UART_PORT", "/dev/cu.usbmodem1302")

    print(f"[HIL] Building bbc_microbit_v2 in {EXAMPLES}")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "west",
            "build",
            "-b",
            "bbc_microbit_v2",
            "basic",
            "-d",
            "basic/build",
            "-p",
            "auto",
        ],
        cwd=EXAMPLES,
        check=True,
    )
    print("[HIL] Build complete; flashing the board")
    subprocess.run(
        [sys.executable, "-m", "west", "flash", "-d", "basic/build"],
        cwd=EXAMPLES,
        check=True,
    )

    print(f"[HIL] Flash complete; testing MCUmgr UART at {port}")
    exercise_mcumgr(port)
    print("[HIL] PASS: build, flash, and MCUmgr UART read/write verified")
