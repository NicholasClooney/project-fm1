#include "ll.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static ll_state s;
static ll_packet out;
static const uint8_t addr[] = {1,2,3,4,5,192};
static const uint8_t frame[27] = {23,0,4,0,0x12,[26]=42};

static ll_packet request(uint32_t t, unsigned ch) {
    return (ll_packet){t,0x8e89bed6,0x555555,ch,36,
        {0x85,34,[8]=1,2,3,4,5,192,0x12,0x34,0x56,0x78,1,2,3,
         1,1,0,6,0,0,0,10,0,9,0,0,0,0,5}};
}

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
    ll_packet req=request(t,39);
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
    if ((hdr&3)==3) p.pdu[2]=2;
    int sent=ll_step(&s,p.at,&p,&out);
    if (sent) {
        assert(out.at==p.at+150 && out.channel==ch);
        assert(out.aa==p.aa && out.crc==p.crc);
    }
    return sent;
}

static unsigned channel(unsigned event) {
    unsigned c=((event+1)*5)%37;
    return c==0 || c==3 ? c : (c%2)*3;
}

static void boundaries(void) {
    assert(ll_init(&s,0,addr,frame,3));
    for (unsigned i=0;i<3;i++) {
        uint32_t at=2000*i;
        assert(ll_step(&s,at,0,&out));
        for (int delta=-1;delta<=1;delta++) {
            ll_state trial=s;
            ll_packet req=request(at+654+delta,37+i);
            assert(!ll_step(&trial,req.at,&req,&out));
            assert(trial.connected==(delta==0));
        }
    }
    uint32_t t=connect_at(0);
    assert(central(t+5*7500+1250,channel(5),1,0));
    t=connect_at(0);
    assert(!central(t+6*7500,channel(6),1,0) && !s.connected);
}

static void termination(void) {
    uint32_t t=connect_at(0);
    assert(central(t,3,3,2) && !s.connected && out.pdu[0]==5 && out.len==2);
    uint32_t restart=t+96+1000;
    for (int delta=-2;delta<=0;delta++) {
        ll_packet req=request(restart+delta,39);
        assert(ll_step(&s,req.at,&req,&out)==(delta==0));
        assert(!s.connected);
    }
    assert(out.channel==37 && out.at==restart);
    ll_packet req=request(restart+654,37);
    assert(!ll_step(&s,req.at,&req,&out) && s.connected);
    assert(ll_send(&s,frame,27));
    assert(central(req.at+2500,3,3,2) && !s.connected && out.len==2);
    for (unsigned ack=0;ack<=1;ack++) {
        t=connect_at(0);
        assert(ll_send(&s,frame,27));
        assert(central(t,3,1,0) && out.len==29);
        assert(central(t+7500,0,11+4*ack,2) && !s.connected);
        assert(out.len==(ack ? 2 : 29));
        if (!ack) assert(!memcmp(out.pdu+2,frame,27));
    }
}

/* Central only learns ACK and sequence bits from replies it actually hears. */
static void losses(void) {
    uint32_t t=connect_at(UINT32_MAX-100000);
    unsigned sent=0, nesn=0, received=0, queued=0, drained=0;
    uint8_t buf[27], tx[27]={23,0,4};
    for (unsigned i=0;i<5000;i++,t+=7500) {
        tx[4]=queued;
        if (ll_send(&s,tx,27)) queued++;
        if (i%7==0) {
            assert(!ll_step(&s,t+297,0,&out) && s.connected);
            continue;
        }
        unsigned hdr=2 | ((sent&1)<<3) | (nesn<<2);
        ll_packet p={t+296,0x78563412,0x030201,channel(i),29,
                     {hdr,27,23,0,4,0,sent}};
        assert(ll_step(&s,p.at,&p,&out));
        if (i%3 && ll_recv(&s,buf)) {
            assert(buf[4]==(uint8_t)drained);
            drained++;
        }
        if (i%5==0) continue;
        if (((out.pdu[0]>>2)&1)!=(sent&1)) sent++;
        if (((out.pdu[0]>>3)&1)==nesn) {
            nesn ^= 1;
            if (out.len==2) {
                assert((out.pdu[0]&3)==1);
            } else {
                assert(out.len==29 && out.pdu[6]==(uint8_t)received);
                received++;
            }
        }
    }
    assert(sent>2000 && received>1500 && queued-received<=1);
    assert(drained+1>=sent && drained<=sent+1);
}

int main(void) {
    boundaries();
    termination();
    losses();
    uint8_t buf[27];
    uint32_t t=connect_at(UINT32_MAX-7100);
    assert(!ll_send(&s,frame,28) && !ll_send(&s,frame,26));
    assert(ll_send(&s,frame,27) && !ll_send(&s,frame,27));
    assert(!central(t,3,2,26));
    assert(!central(t-1,3,2,27) && !central(t,0,2,27));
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
    assert(!central(t+1251,3,1,0));
    for (unsigned i=1;i<=40;i++) {
        assert(central(t+i*7500,channel(i),1,0));
    }
    ll_disconnect(&s,t+41*7500);
    assert(!s.connected && ll_step(&s,t+41*7500,0,&out) && out.channel==37);
    printf("LL passed, state %zu bytes\n",sizeof s);
}
