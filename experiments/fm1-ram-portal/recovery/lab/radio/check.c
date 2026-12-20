// SPDX-License-Identifier: MPL-2.0
/* Test only the app dispatch and fixed discovery frames. Platform simulated. */
#include <assert.h>
#include <stdint.h>
#include <string.h>
#define FM1B_WIFI_AP 1
#define WIFI_MODE_AP 1
static int midi,udp,ap;
static void (*receiver)(void *,uint32_t,uint16_t,const uint8_t *,uint32_t,int64_t);
static void plat_wifi_mode(int mode) {assert(mode==WIFI_MODE_AP); ap=1;}
static int plat_net_udp_open(uint16_t port,void (*rx)(void *,uint32_t,uint16_t,const uint8_t *,uint32_t,int64_t),void *ctx)
{assert(port==37111 && !ctx); receiver=rx; return 0;}
static int plat_net_udp_send(uint16_t from,uint32_t ip,uint16_t to,const void *p,uint32_t n)
{assert(from==37111 && ip==123 && to==555 && n==5 && !memcmp(p,"\x7d""FM\x01\x01",5)); udp++; return 0;}
static int plat_sysex_send(const uint8_t *p,uint32_t n)
{assert(n==7 && !memcmp(p,"\xf0\x7d""FM\x01\x01\xf7",7)); midi++; return 0;}
#include "src/app.c"
int main(void){
    uint8_t q[]={0x7d,'F','M',1,0,0};
    app_ui_init(); assert(ap && receiver);
    for(int n=0;n<7;n++){
        assert(app_sysex(q,n)==(n==5));
        receiver(0,123,555,q,n,0);
    }
    for(int i=0;i<5;i++){
        q[i]^=1;
        assert(!app_sysex(q,5));
        receiver(0,123,555,q,5,0);
        q[i]^=1;
    }
    assert(midi==1 && udp==1);
}
