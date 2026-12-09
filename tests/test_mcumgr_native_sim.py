"""MCUmgr UART integration test against Zephyr native_sim (Linux only)."""

import os
import platform
import pty
import subprocess
import sys
import termios
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from mcumgr_uart import exercise_mcumgr  # noqa: E402
from native_sim_transport import NativeSimPtyTransport  # noqa: E402

pytestmark = pytest.mark.skipif(
    platform.system() != "Linux" or os.environ.get("MCUMGR_NATIVE_SIM") != "1",
    reason="run with MCUMGR_NATIVE_SIM=1 on Linux after building the native_sim target",
)


def test_mcumgr_uart_on_native_sim() -> None:
    executable = ROOT / "examples/basic/build-native/zephyr/zephyr.exe"
    assert executable.is_file(), f"native_sim executable not found: {executable}"

    master_fd, slave_fd = pty.openpty()
    termios.tcflush(slave_fd, termios.TCIOFLUSH)
    port = os.ttyname(slave_fd)
    process = subprocess.Popen(
        [str(executable), f"uart_1_port={port}"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        time.sleep(0.2)
        if process.poll() is not None:
            output, _ = process.communicate()
            pytest.fail(f"native_sim exited during startup ({process.returncode}):\n{output}")

        print(f"[native_sim] MCUmgr UART connected through PTY {port}")
        exercise_mcumgr("native_sim", NativeSimPtyTransport(master_fd))
        print("[native_sim] PASS: MCUmgr UART read/write verified")
    finally:
        process.terminate()
        try:
            output, _ = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()
        if process.returncode not in (0, -15):
            print(f"[native_sim] process output:\n{output}")
        os.close(master_fd)
        os.close(slave_fd)
