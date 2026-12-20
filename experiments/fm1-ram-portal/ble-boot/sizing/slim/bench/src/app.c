#if LAB>=4
#include "stream.h"
#endif
// SPDX-License-Identifier: MPL-2.0
/* Sizing fixture only. A versioned, fixed-size discovery ping. Never install. */
static int probe_ping(const uint8_t *p, uint32_t n)
{
    return n == 5 && p[0] == 0x7d && p[1] == 'F' && p[2] == 'M' && p[3] == 1 && p[4] == 0;
}
static const uint8_t probe_reply[] = {0xf0,0x7d,'F','M',1,1,0xf7};
int app_sysex(const uint8_t *p, uint32_t n)
{
#if LAB>=4
    uint8_t reply[7]={0xf0,0,0,0,0,0,0xf7};
    if(lab_feed(p,n,reply+1)){(void)plat_sysex_send(reply,7);return 1;}
#endif
    if (!probe_ping(p,n)) return 0;
    (void)plat_sysex_send(probe_reply,sizeof probe_reply);
    return 1;
}
#if FM1B_WIFI_AP
static void probe_rx(void *ctx,uint32_t ip,uint16_t port,const uint8_t *p,uint32_t n,int64_t ts)
{
    (void)ctx; (void)ts;
#if LAB>=4
    uint8_t ack[5];
    if(lab_feed(p,n,ack)){(void)plat_net_udp_send(37111,ip,port,ack,5);return;}
#endif
    if (probe_ping(p,n))
        (void)plat_net_udp_send(37111,ip,port,probe_reply+1,sizeof probe_reply-2);
}
#endif
void app_ui_init(void)
{
#if FM1B_WIFI_AP
    plat_wifi_mode(WIFI_MODE_AP);
    (void)plat_net_udp_open(37111,probe_rx,0);
#endif
}
void app_init(void) {}
void app_panic(void) {}
void app_frame(void) {}
void app_input_only(void) {}
void app_say(const char *a,const char *b) {(void)a; (void)b;}
void app_render(int32_t *lr,uint32_t n,uint32_t master_q12)
{
    (void)master_q12;
    for (uint32_t i=0;i<2*n;i++) lr[i]=0;
}
