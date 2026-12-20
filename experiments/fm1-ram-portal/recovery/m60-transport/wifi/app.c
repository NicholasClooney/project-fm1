// SPDX-License-Identifier: MPL-2.0
/* Offline PI32v2 sizing only. No dispatch of staged bytes. */
#include "feed.h"
static void probe_rx(void *ctx, uint32_t ip, uint16_t port, const uint8_t *p,
                     uint32_t n, int64_t ts)
{
    (void)ctx;
    (void)ts;
    uint8_t ack[2];
    if (feed((volatile uint8_t *)0x01c30000, p, n, ack))
        (void)plat_net_udp_send(37111, ip, port, ack, sizeof ack);
}

void app_ui_init(void)
{
#if FM1B_WIFI_AP
    plat_wifi_mode(WIFI_MODE_AP);
#else
    plat_wifi_mode(WIFI_MODE_AUTO);
    (void)plat_wifi_join_ssid((const uint8_t *)"LAB", 3, "");
#endif
    (void)plat_net_udp_open(37111, probe_rx, 0);
}

int app_sysex(const uint8_t *p, uint32_t n)
{
    (void)p;
    (void)n;
    return 0;
}
