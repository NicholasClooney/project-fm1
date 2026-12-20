#include "ll.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static ll_state s;
static ll_packet out;
static const uint8_t addr[] = {1,2,3,4,5,192};
static const uint8_t frame[27] = {23,0,4,0,0x12,[26]=42};

static uint32_t connect_at(uint32_t t) {
    assert(!ll_init(&s,t,addr,frame,32));
    assert(ll_init(&s,t,addr,frame,3));
    for (unsigned i=0; i<3; i++) {
        assert(ll_step(&s,t,0,&out));
        assert(out.channel == 37+i && out.pdu[0]==64 && out.len==11);
        assert(!memcmp(out.pdu+2,addr,6));
        if (i<2) t+=2000;
    }
    t += 80+72+150+352;
    ll_packet req = {t,0x8e89bed6,0x555555,39,36,
        {0x85,34,[8]=1,2,3,4,5,192,0x12,0x34,0x56,0x78,1,2,3,
         1,1,0,6,0,0,0,10,0,9,0,0,0,0,5}};
    unsigned fields[] = {8,21,24,28,30,34,35};
    unsigned bad[] = {0,6,5,9,1,32,17};
    for (unsigned i=0;i<7;i++) {
        ll_packet b=req;
        b.pdu[fields[i]]=bad[i];
        assert(!ll_step(&s,t,&b,&out) && !s.connected);
    }
    assert(!ll_step(&s,t,&req,&out) && s.connected && !s.synced);
    assert(s.next==t+2500 && s.channel==3);
    return t+2500;
}

static int central(uint32_t anchor, unsigned ch, unsigned hdr, unsigned n) {
    ll_packet p={anchor+80+8*n,0x78563412,0x030201,ch,n+2,{hdr,n}};
    memcpy(p.pdu+2,frame,n);
    if (hdr==3) p.pdu[2]=2;
    int sent=ll_step(&s,p.at,&p,&out);
    if (sent) {
        assert(out.at==p.at+150 && out.channel==ch);
        assert(out.aa==p.aa && out.crc==p.crc);
    }
    return sent;
}

int main(void) {
    uint8_t buf[27];
    uint32_t t=connect_at(UINT32_MAX-7100);
    assert(!ll_send(&s,frame,28) && !ll_send(&s,frame,26));
    assert(ll_send(&s,frame,27) && !ll_send(&s,frame,27));
    assert(!central(t-1,3,2,27) && !central(t,0,2,27));
    assert(!central(t,3,2,26));
    t+=1250;
    assert(central(t,3,2,27) && out.pdu[0]==6 && out.len==29);
    assert(ll_recv(&s,buf)==27 && !memcmp(buf,frame,27));
    /* Lose the peripheral reply. Central repeats the original SN and NESN. */
    assert(central(t+7500,0,2,27) && out.pdu[0]==6);
    assert(!memcmp(out.pdu+2,frame,27) && !ll_recv(&s,buf));
    /* Entire event lost, then ACK both directions. */
    assert(central(t+22500,0,14,27) && out.pdu[0]==9 && !s.tx_len);
    assert(ll_send(&s,frame,27));
    /* RX queue full. Empty reply remains outstanding. */
    assert(central(t+30000,3,6,27) && out.pdu[0]==9 && out.len==2);
    assert(ll_recv(&s,buf)==27);
    assert(central(t+37500,0,2,27) && out.pdu[0]==6 && out.len==29);
    uint32_t end=t+37500+296+100000;
    assert(!ll_step(&s,end-1,0,&out) && s.connected);
    assert(!ll_step(&s,end,0,&out) && !s.connected && !ll_recv(&s,buf));
    assert(!ll_send(&s,frame,27));
    t=connect_at(0);
    assert(!ll_step(&s,t+45000,0,&out) && !s.connected);
    t=connect_at(0);
    assert(central(t,3,3,2) && !s.connected && out.pdu[0]==5);
    t=connect_at(0);
    assert(!central(t+1251,3,1,0));
    for (unsigned i=1;i<=40;i++) {
        unsigned c=((i+1)*5)%37;
        unsigned ch=c==0 || c==3 ? c : (c%2)*3;
        assert(central(t+i*7500,ch,1,0));
    }
    ll_disconnect(&s,t+41*7500);
    assert(!s.connected && ll_step(&s,t+41*7500,0,&out) && out.channel==37);
    printf("LL passed, state %zu bytes\n",sizeof s);
}
