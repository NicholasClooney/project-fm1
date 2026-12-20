#include <stdio.h>
#include <stdint.h>
#include <assert.h>
#include <string.h>
// SPDX-License-Identifier: MPL-2.0
static uint8_t ack[5];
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
{assert(from==37111 && ip==123 && to==555 && n==5); memcpy(ack,p,5); udp++; return 0;}
static int plat_sysex_send(const uint8_t *p,uint32_t n)
{assert(n==7 && p[0]==240 && p[6]==247); memcpy(ack,p+1,5); midi++; return 0;}
#include "src/app.c"

static uint8_t object[LAB_COUNT*4096],flash[1048576],pkt[LAB_PKT];
static unsigned journal,writes,cut,broken;
static uint32_t hashes[LAB_COUNT];
static int rd(unsigned a,uint8_t*b){memcpy(b,flash+a,4096);return 1;}
static int wr(unsigned a,const uint8_t*b){
    assert(a>=0x4000 && a+4096<=0x4000+sizeof object);writes++;
    memset(flash+a,255,4096);
    memcpy(flash+a,b,broken?2048:4096);
    return 1;
}
static int record(unsigned n){if(cut)return 0;journal=n;return 1;}
static void pack(unsigned i){
    pkt[0]=125;pkt[1]=70;pkt[2]=77;pkt[3]=i%128;pkt[4]=i/128;
    for(int j=0;j<128;j++){
        uint8_t v=object[i*128+j];
        pkt[5+2*j]=v/16;pkt[6+2*j]=v%16;
    }
    uint32_t c=lab_crc(pkt,261);
    for(int j=268;j>=261;j--){pkt[j]=c%16;c>>=4;}
}
int main(void){
    assert(lab_crc((const uint8_t*)"123456789",9)==0xcbf43926u);
    uint32_t x=928;
    for(unsigned i=0;i<sizeof object;i++){x=x*1664525+1013904223;object[i]=x>>24;}
    memset(flash,0x55,sizeof flash);
    for(int i=0;i<LAB_COUNT;i++)hashes[i]=lab_crc(object+i*4096,4096);
    app_ui_init(); assert(ap && receiver);
    ops=(struct lab_backend){rd,wr,record,hashes};
    for(unsigned i=0;i<1600;i++){
        if(i<1599 && !(i%7)){pack(i+1);assert(lab_feed(pkt,sizeof pkt,ack)&&expected==i);}
        pack(i);
        assert(!lab_feed(pkt,268,ack));
        pkt[10]^=1;assert(!lab_feed(pkt,sizeof pkt,ack)&&expected==i);pkt[10]^=1;
        if(i==31){hashes[0]^=1;assert(!lab_feed(pkt,sizeof pkt,ack)&&!writes);hashes[0]^=1;}
        if(i==63){broken=1;assert(!lab_feed(pkt,sizeof pkt,ack)&&journal==1);broken=0;}
        if(i%32==31){
            cut=1;assert(!lab_feed(pkt,sizeof pkt,ack));cut=0;
            unsigned before=writes;
            expected=journal*32;memset(stage,0,sizeof stage);
            for(unsigned k=expected;k<=i;k++){pack(k);assert(lab_feed(pkt,sizeof pkt,ack));}
            assert(writes==before && stream_result==hashes[i/32]);
        }else {
            if(i%2) receiver(0,123,555,pkt,sizeof pkt,0);
            else assert(app_sysex(pkt,sizeof pkt));
            assert(expected==i+1);
        }
        memset(ack,255,5);
        if(i%2) assert(app_sysex(pkt,sizeof pkt));
        else receiver(0,123,555,pkt,sizeof pkt,0);
        assert(ack[3]+128u*ack[4]==i+1);
    }
    assert(journal==50 && writes==51 && !memcmp(flash+0x4000,object,sizeof object));
    for(unsigned i=0;i<sizeof flash;i++)if(i<0x4000||i>=0x4000+sizeof object)assert(flash[i]==0x55);
    printf("mock UDP ACK %d, SysEx ACK %d\n",udp,midi);
    puts("PASS 200 KiB, 1600 chunks, CRC, truncation, duplicates, gaps, replay after 50 unrecorded writes, partial write and retry, no changed guard bytes. Host mock only.");
}
