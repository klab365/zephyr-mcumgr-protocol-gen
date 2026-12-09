#include <zephyr/init.h>
#include <zephyr/kernel.h>
#include <zephyr/mgmt/mcumgr/mgmt/mgmt.h>
#include <zephyr/mgmt/mcumgr/mgmt/mgmt_defines.h>
#include <zephyr/mgmt/mcumgr/mgmt/handlers.h>

#include <zcbor_common.h>
#include <zcbor_decode.h>
#include <zcbor_encode.h>

#include <string.h>

#include "protocol_decode.h"
#include "protocol_encode.h"
#include "protocol_ids.h"

static bool device_enabled = true;

static int append_encoded_payload(struct smp_streamer *stream, const uint8_t *payload,
                                 size_t payload_len)
{
    zcbor_state_t *writer = stream->writer->zs;
    size_t remaining = (size_t)(writer->payload_end - writer->payload_mut);

    if (payload_len > remaining) {
        return MGMT_ERR_EMSGSIZE;
    }

    memcpy(writer->payload_mut, payload, payload_len);
    writer->payload_mut += payload_len;
    stream->writer->nb->len = writer->payload_mut - stream->writer->nb->data;
    return MGMT_ERR_EOK;
}

static int device_info_read(struct smp_streamer *stream)
{
    const struct net_buf *request = stream->reader->nb;
    struct device_info_response response = {
        .firmware = {
            .value = (const uint8_t *)"mcumgr-protocol-example",
            .len = sizeof("mcumgr-protocol-example") - 1U,
        },
        .uptime_seconds = k_uptime_get_32() / 1000U,
        .enabled = device_enabled,
    };
    uint8_t payload[64];
    size_t payload_len;

    if (cbor_decode_device_info_request(request->data, request->len, NULL, NULL) !=
        ZCBOR_SUCCESS) {
        return MGMT_ERR_EINVAL;
    }

    if (cbor_encode_device_info_response(payload, sizeof(payload), &response, &payload_len) !=
        ZCBOR_SUCCESS) {
        return MGMT_ERR_EMSGSIZE;
    }

    return append_encoded_payload(stream, payload, payload_len);
}

static int device_info_configure(struct smp_streamer *stream)
{
    const struct net_buf *request = stream->reader->nb;
    struct configure_request decoded_request;
    struct configure_response response;
    uint8_t payload[32];
    size_t payload_len;

    if (cbor_decode_configure_request(request->data, request->len, &decoded_request, NULL) !=
        ZCBOR_SUCCESS) {
        return MGMT_ERR_EINVAL;
    }

    device_enabled = decoded_request.enabled;
    response.success = true;
    response.enabled = device_enabled;

    if (cbor_encode_configure_response(payload, sizeof(payload), &response, &payload_len) !=
        ZCBOR_SUCCESS) {
        return MGMT_ERR_EMSGSIZE;
    }

    return append_encoded_payload(stream, payload, payload_len);
}

static const struct mgmt_handler device_info_handlers[] = {
    [MCUMGR_DEVICE_INFO_READ_ID] = {
        .mh_read = device_info_read,
        .mh_write = NULL,
    },
    [MCUMGR_DEVICE_INFO_CONFIGURE_ID] = {
        .mh_read = NULL,
        .mh_write = device_info_configure,
    },
};

static struct mgmt_group device_info_group = {
    .mg_handlers = device_info_handlers,
    .mg_handlers_count = ARRAY_SIZE(device_info_handlers),
    .mg_group_id = MCUMGR_GROUP_DEVICE_INFO_ID,
    .custom_payload = true,
};

static void device_info_register(void)
{
    mgmt_register_group(&device_info_group);
}

MCUMGR_HANDLER_DEFINE(device_info, device_info_register);
