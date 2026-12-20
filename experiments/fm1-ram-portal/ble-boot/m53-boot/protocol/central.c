#include "link.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static Link link;
static uint8_t memory[MAX_IMAGE+2];
static uint64_t now;
static unsigned sn, nesn;

static void start(unsigned size) {
    memset(memory,0xa5,sizeof memory);
    assert(advertise(&link,memory+1,size));
    assert(link.tx[0]==0x40 && link.tx_len==11 && !scan(&link));
    tx_done(&link);
    assert(scan(&link) && link.tx[0]==0x44 && !memcmp(link.tx+10,"M53",3));
    tx_done(&link);
    assert(!connect_link(&link,10,8,80,1,5));
    assert(!connect_link(&link,10,8,80,3,17));
    assert(!connect_link(&link,10,40,80,3,5));
    assert(!connect_link(&link,UINT64_MAX,8,80,3,5));
    assert(connect_link(&link,10,8,80,5,5));
    assert(!connect_link(&link,10,8,80,5,5) && !scan(&link));
    assert(!tick(&link,9));
    now=10;
    sn=nesn=0;
}

static bool exchange(unsigned id, const uint8_t *payload, unsigned n) {
    uint8_t packet[MAX_PDU]={id|(sn<<3)|(nesn<<2),n};
    assert(n<=27);
    memcpy(packet+2,payload,n);
    tx_done(&link);
    assert(tick(&link,now));
    bool ok=receive(&link,packet,n+2,now);
    now+=8;
    if (!ok) {
        assert(link.aborted && !link.offset && !link.stage);
        return false;
    }
    assert(link.busy && link.tx_len<=MAX_PDU && link.tx_len==link.tx[1]+2);
    assert(!receive(&link,packet,n+2,now-8));
    sn=(link.tx[0]>>2)&1;
    nesn=1-((link.tx[0]>>3)&1);
    return true;
}

#define SEND(id,...) assert(exchange(id,(uint8_t[]){__VA_ARGS__},sizeof((uint8_t[]){__VA_ARGS__})))
static void request(unsigned cid, const uint8_t *p, unsigned n) {
    uint8_t sdu[27]={n,0,cid,0};
    assert(n<=23);
    memcpy(sdu+4,p,n);
    assert(exchange(2,sdu,n+4));
    if (link.tx[1]) {
        assert((link.tx[0]&3)==2 && link.tx[4]==cid && link.tx[2]+6==link.tx_len);
    }
}
#define ATT(...) request(4,(uint8_t[]){__VA_ARGS__},sizeof((uint8_t[]){__VA_ARGS__}))
#define RESPONSE(...) do { const uint8_t bytes[]={__VA_ARGS__}; \
    assert(link.tx_len==6+sizeof bytes && !memcmp(link.tx+6,bytes,sizeof bytes)); } while(0)

static void discovery(void) {
    start(16);
    SEND(3,8,0,0,0,0,0,0,0,0);
    assert(link.channel==2 && link.tx[2]==9 && link.tx_len==11);
    SEND(3,0x55);
    assert(link.channel==0 && link.tx[2]==7 && link.tx[3]==0x55);
    ATT(2,247,0);
    RESPONSE(3,23,0);
    ATT(16,1,0,255,255,0,40);
    assert(link.tx[6]==17 && link.tx[7]==20 && link.tx[10]==3 && link.tx[12]==1);
    ATT(16,4,0,255,255,0,40);
    RESPONSE(1,16,4,0,10);
    ATT(8,1,0,3,0,3,40);
    assert(link.tx_len==29 && link.tx[6]==9 && link.tx[10]==8 && link.tx[11]==3);
    uint8_t uuid[16];
    memcpy(uuid,link.tx+13,16);
    ATT(4,1,0,3,0);
    RESPONSE(5,1,1,0,0,40,2,0,3,40);
    ATT(4,3,0,3,0);
    assert(link.tx[7]==2 && !memcmp(uuid,link.tx+10,16));
    ATT(10,3,0);
    RESPONSE(1,10,3,0,2);
    ATT(18,4,0);
    RESPONSE(1,18,4,0,1);
    ATT(18,2,0);
    RESPONSE(1,18,2,0,3);
    ATT(18,3,0,0,0,0,0);
    RESPONSE(1,18,3,0,13);
    ATT(0x52,3,0,0,0,0,0,1);
    assert(link.tx_len==2 && !link.offset);
    SEND(2,4,0,5,0,0x12,7,0,0);
    RESPONSE(1,7,2,0,0,0);
    SEND(2,7,0,6,0,1,0,0,0,0,0,0);
    RESPONSE(5,5);
    assert(!tick(&link,now)); // TX still owned, skip this interval.
    now+=8;
    assert(!exchange(3,(uint8_t[]){2,19},2));
}

static void retries(void) {
    start(16);
    SEND(2,9,0,4,0,18,3,0,0);
    assert(!link.offset && link.tx_len==2);
    SEND(1,0,0,0,42,43);
    RESPONSE(19);
    assert(link.offset==2);
    uint8_t reply[7];
    memcpy(reply,link.tx,7);
    sn^=1;
    nesn^=1;
    SEND(1,0,0,0,42,43);
    assert(!memcmp(reply,link.tx,7) && link.offset==2);
    nesn^=1;
    ATT(18,3,0,2,0,0,0,44);
    assert(!memcmp(reply,link.tx,7) && link.offset==2);
    ATT(18,3,0,0,0,0,0,42,43);
    RESPONSE(19);
    assert(link.offset==2);
    ATT(18,3,0,0,0,0,0,42,99);
    RESPONSE(1,18,3,0,128);
    ATT(18,3,0,3,0,0,0,44);
    RESPONSE(1,18,3,0,128);
    ATT(18,3,0,255,255,255,255,44);
    RESPONSE(1,18,3,0,128);
    assert(link.offset==2 && memory[2]==43 && memory[3]==0xa5);
    ATT(18,3,0,2,0,0,0,44);
    RESPONSE(19);
    ATT(18,3,0,0,0,0,0,42,43);
    RESPONSE(1,18,3,0,128);
    assert(link.offset==3);
    disconnect_link(&link);
    assert(!link.offset && !link.stage);
    start(16);
    ATT(18,3,0,3,0,0,0,45);
    RESPONSE(1,18,3,0,128);
    assert(!tick(&link,link.deadline) && link.aborted);
}

static void malformed(void) {
    assert(!advertise(&link,memory,15));
    assert(!advertise(&link,memory,MAX_IMAGE+1));
    start(16);
    assert(!exchange(1,(uint8_t[]){1},1));
    start(16);
    SEND(2,8,0,4,0,18,3,0,0);
    assert(!tick(&link,link.deadline) && link.aborted && !link.used);
    start(16);
    SEND(2,8,0,4,0,18,3,0,0,0,0,0,1);
    assert(link.offset==1);
    nesn^=1;
    assert(!exchange(3,(uint8_t[]){2,19},2));
    start(16);
    assert(!exchange(2,(uint8_t[]){24,0,4,0},4));
    start(16);
    SEND(2,1,0,4,0);
    assert(!exchange(1,(uint8_t[]){0,0},2));
    start(16);
    SEND(2,1,0,4,0);
    assert(!exchange(2,(uint8_t[]){1,0,4,0},4));
    start(16);
    assert(tick(&link,26) && link.unmapped==15);
    assert(!receive(&link,(uint8_t[]){2,27},2,26));
}

static void transfer(uint32_t size) {
    start(size);
    uint8_t p[23]={18,3,0};
    for (uint32_t at=0;at<size;) {
        unsigned n=size-at>16 ? 16 : size-at;
        for (unsigned i=0;i<4;i++) p[3+i]=at>>(8*i);
        for (unsigned i=0;i<n;i++) p[7+i]=(at+i)%251;
        request(4,p,7+n);
        RESPONSE(19);
        at+=n;
        assert(link.offset==at);
    }
    if (size == 65537) {
        // Last byte at 0x10000. Its low half alone aliases byte zero.
        request(4,p,8);
        RESPONSE(19);
        p[7]^=1;
        request(4,p,8);
        RESPONSE(1,18,3,0,128);
        ATT(18,3,0,0,0,0,0,0);
        RESPONSE(1,18,3,0,128);
        ATT(18,3,0,0,0,1,0,0,1);
        RESPONSE(1,18,3,0,128);
        assert(link.offset==size);
    }
    for (uint32_t i=0;i<size;i++) assert(memory[i+1]==i%251);
    for (unsigned i=0;i<4;i++) p[3+i]=size>>(8*i);
    request(4,p,8);
    RESPONSE(1,18,3,0,128);
    assert(memory[0]==0xa5 && memory[size+1]==0xa5 && link.offset==size);
    printf("%u bytes, %u writes OK\n",size,(size+15)/16);
}

int main(void) {
    discovery();
    retries();
    malformed();
    transfer(16);
    transfer(65537);
    transfer(88*1024);
    transfer(MAX_IMAGE);
    transfer(17); // shrink after maximum, partial tail
    printf("PASS sizeof(Link)=%zu\n",sizeof(Link));
}
