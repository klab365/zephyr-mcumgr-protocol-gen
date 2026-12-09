"""SMP serial transport over a host-created PTY for native_sim tests."""

import asyncio
import os
import select

from smp import packet


class NativeSimPtyTransport:
    """Speak Zephyr's MCUmgr serial framing through an existing PTY master fd."""

    def __init__(self, master_fd: int, timeout_s: float = 3.0) -> None:
        self._master_fd = master_fd
        self._timeout_s = timeout_s
        self._receive_buffer = bytearray()
        self._smp_server_transport_buffer_size = 512

    @property
    def mtu(self) -> int:
        return self._smp_server_transport_buffer_size

    @property
    def max_unencoded_size(self) -> int:
        return self._smp_server_transport_buffer_size

    async def connect(self, address: str, timeout_s: float) -> None:
        del address, timeout_s

    async def disconnect(self) -> None:
        pass

    def initialize(self, smp_server_transport_buffer_size: int) -> None:
        self._smp_server_transport_buffer_size = smp_server_transport_buffer_size

    async def send(self, data: bytes) -> None:
        for fragment in packet.encode(data, line_length=128):
            offset = 0
            while offset < len(fragment):
                offset += os.write(self._master_fd, fragment[offset:])

    async def receive(self) -> bytes:
        decoder = packet.decode()
        next(decoder)
        while True:
            fragment = await asyncio.to_thread(self._read_fragment)
            try:
                decoder.send(fragment)
            except StopIteration as response:
                return bytes(response.value)

    async def send_and_receive(self, data: bytes) -> bytes:
        await self.send(data)
        return await self.receive()

    def _read_fragment(self) -> bytes:
        while b"\n" not in self._receive_buffer:
            ready, _, _ = select.select([self._master_fd], [], [], self._timeout_s)
            if not ready:
                raise TimeoutError("native_sim UART response timed out")
            self._receive_buffer.extend(os.read(self._master_fd, 4096))

        end = self._receive_buffer.index(b"\n") + 1
        fragment = bytes(self._receive_buffer[:end])
        del self._receive_buffer[:end]
        return fragment
