#include <assert.h>
#define TEST
#include "bus.c"

static U reg[0x31020/4], ticks, pulses, sample_count, fault, entry, ack, reads;
static B dreg[256];
#define R(k) reg[(k)/4]
static void emulate(void) {
    U k=bus.key, v=bus.value;
    assert(k<sizeof reg && k%4==0);
    if (bus.op==WAIT) {
        ticks+=v;
        return;
    }
    if (bus.op==WRITE) {
        if (k==PORT) {
            if (v) ++pulses;
            else { assert(pulses==8); pulses=0; }
        }
        if (k==0x2802c) {
            ack=(ack<<9)|v;
            R(0x28030)&=~v;
        }
        if (k==BBP && (v&(1<<17))) {
            assert(R(k)==(v^(1<<17)));
            if ((v>>8)==0xad1) entry=v&255;
            if ((v>>8)==0xbd3) {
                assert(R(0x31018)==0xad002);
                v=dreg[entry];
                ++reads;
            } else R(0x31018)=v;
            v&=~(1<<17);
        }
        R(k)=v;
        return;
    }
    bus.reply=R(k);
    if (k==BBP && fault==1) bus.reply=1<<17;
    if (k==PORT) {
        if (R(DET)&(1<<24)) {
            assert(ticks>=110);
            ++sample_count;
            U cap=(R(CAP)>>19)&127, f=(R(CODE)>>5)&255;
            bus.reply=fault==2 ? 0 : (f+2*cap>=185 ? 1<<18 : 1<<17);
        } else bus.reply=fault==3 ? 0 : 32|((R(MUX)&0x3ff)<<7);
    }
}

int main(void) {
    dreg[4]=254; dreg[6]=246;
    dreg[5]=250; dreg[9]=255;
    R(0x2fc10)=0x80008080;
    R(0x2fc08)=0x03100000;
    assert(probe(0,0,0,0)==0);
    assert(limits[47]==63 && ticks==110*(sample_count+1)+80);
    assert(((R(CAP)>>19)&127)==bank(121) && (R(CAP)&4095)==101);
    assert(R(0x11960)==0x5091feff && R(0x1195c)==R(0x11960));
    assert(reads==8 && R(0x2fc10)==0x80037b7f && R(0x2fc08)==0x031ffc00);
    words[1]=121<<21;
    assert(!probe(5,0,0,127) && words[1]==((121<<21)|(bank(121)<<9)));
    assert(probe(5,0,0,127)<0);
    for (U i=0; i<4; ++i) dc[i][0]=i;
    for (U i=128; i<224; ++i) {
        assert(!probe(5,0,0,i));
        assert((words[0]>>12)==(U)((i>=133)+(i>=180)+(i>=186)));
    }
    assert(probe(5,0,0,224)<0);
    for (fault=1; fault<=3; ++fault) assert(probe(0,0,0,0)<0);
    fault=0;
    assert(!probe(1,0,0,0));
    assert(channels[80][0]==80*257 && R(0x28000)==0x6001 && ram[0]==0x8040);
    B data[252]={7};
    assert(probe(3,data,252,1)<0);
    assert(probe(3,data,251,1)==0 && probe(3,data,1,2)==1);
    assert(CTRL(0x1c)==0x106 && CTRL(0x64)==0 && held==3);
    assert(probe(3,data,1,1)<0);
    CTRL(0x64)=1;
    R(0x28030)=257;
    CTRL(0x66)=1;
    CTRL(0x38)=1;
    CTRL(0x2a)=256;
    ram[0x198/2]=83;
    ack=0;
    assert(probe(2,data,1,0)==1 && data[0]==83 && !CTRL(0x66));
    assert(held==2 && ack==(256<<9|1));
    R(0x28030)=256;
    CTRL(0x3a)=1;
    CTRL(0x28)=256;
    ram[0x2b4/2]=54;
    assert(probe(2,data,1,1)==1 && data[0]==54);
    R(0x28030)=256;
    assert(probe(2,data,0,1)<0);
    R(0x28030)=256;
    CTRL(0x66)=257;
    assert(probe(2,data,1,0)<0);
    R(0x28050)=R(0x2804c)=1;
    assert(probe(2,data,1,0)<0);
    assert(probe(4,0,0,0)<0);
    R(0x28050)=0;
    R(0x28038)=2;
    assert(probe(4,0,0,0)<0);
    R(0x28038)=0;
    assert(!probe(4,0,0,0));
}
