#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "protocol_ids.h"

int main(void)
{
    printk("MCUmgr device_info group=%u read=%u op=%u configure=%u op=%u\n",
           MCUMGR_GROUP_DEVICE_INFO_ID, MCUMGR_DEVICE_INFO_READ_ID,
           MCUMGR_DEVICE_INFO_READ_OP, MCUMGR_DEVICE_INFO_CONFIGURE_ID,
           MCUMGR_DEVICE_INFO_CONFIGURE_OP);
    return 0;
}
