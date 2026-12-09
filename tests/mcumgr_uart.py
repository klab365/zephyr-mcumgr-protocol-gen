"""Typed MCUmgr request models and UART checks using the smpclient library."""

import asyncio

from smp import error as smp_error
from smp import message as smp_message
from smpclient import SMPClient
from smpclient.generics import error, success
from smpclient.transport import SMPTransport
from smpclient.transport.serial import SMPSerialTransport

GROUP_ID = 66
READ_ID = 0
CONFIGURE_ID = 1


class _DeviceInfoErrorV1(smp_error.ErrorV1):
    _GROUP_ID = GROUP_ID


class _DeviceInfoErrorV2(smp_error.ErrorV2[smp_error.MGMT_ERR]):
    _GROUP_ID = GROUP_ID


class _DeviceInfoGroup:
    _ErrorV1 = _DeviceInfoErrorV1
    _ErrorV2 = _DeviceInfoErrorV2


class DeviceInfoReadResponse(smp_message.ReadResponse):
    _GROUP_ID = GROUP_ID
    _COMMAND_ID = READ_ID

    firmware: str
    uptime_seconds: int
    enabled: bool


class DeviceInfoReadRequest(smp_message.ReadRequest, _DeviceInfoGroup):
    _GROUP_ID = GROUP_ID
    _COMMAND_ID = READ_ID
    _Response = DeviceInfoReadResponse


class DeviceInfoConfigureResponse(smp_message.WriteResponse):
    _GROUP_ID = GROUP_ID
    _COMMAND_ID = CONFIGURE_ID

    success: bool
    enabled: bool


class DeviceInfoConfigureRequest(smp_message.WriteRequest, _DeviceInfoGroup):
    _GROUP_ID = GROUP_ID
    _COMMAND_ID = CONFIGURE_ID
    _Response = DeviceInfoConfigureResponse

    enabled: bool


async def _request_with_sizes(
    client: SMPClient, request: smp_message.Request, label: str
) -> smp_message.Response:
    response = await client.request(request)
    print(
        f"[MCUmgr] {label}: request={len(request.BYTES)} B, "
        f"response={len(response.smp_data)} B "
        "(SMP packets including headers; UART framing excluded)"
    )
    return response


async def _exercise_mcumgr(port: str, transport: SMPTransport) -> None:
    async with SMPClient(transport, port) as client:
        status = await _request_with_sizes(client, DeviceInfoReadRequest(), "read")
        assert success(status), f"MCUmgr read failed: {status}"
        assert status.firmware == "mcumgr-protocol-example"
        assert isinstance(status.uptime_seconds, int)
        assert status.enabled is True

        configured = await _request_with_sizes(
            client, DeviceInfoConfigureRequest(enabled=False), "configure(false)"
        )
        assert success(configured), f"MCUmgr configure(false) failed: {configured}"
        assert configured.success is True
        assert configured.enabled is False

        status = await _request_with_sizes(client, DeviceInfoReadRequest(), "read-after-write")
        assert success(status), f"MCUmgr read-after-write failed: {status}"
        assert status.enabled is False

        configured = await _request_with_sizes(
            client, DeviceInfoConfigureRequest(enabled=True), "configure(true)"
        )
        assert success(configured), f"MCUmgr configure(true) failed: {configured}"
        assert configured.enabled is True


def exercise_mcumgr(port: str, transport: SMPTransport | None = None) -> None:
    """Run typed SMP read/write/read checks against an SMP endpoint."""
    selected_transport = transport or SMPSerialTransport(timeout=0.25)
    asyncio.run(_exercise_mcumgr(port, selected_transport))
