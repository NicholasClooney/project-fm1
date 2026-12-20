#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef MOCK
static unsigned seed,shadow;
#define TRACE(t,a,b,c) printf("%s %u %u %u\n",t,(unsigned)(a),(unsigned)(b),(unsigned)(c))
#endif
#define TEST
#include "radio.c"
#ifdef MOCK
static void emulate(void) {
    if(bus.op==WRITE && bus.key!=BBP && bus.key!=0x11930) shadow=bus.value;
    bus.reply=bus.op==SPI?1:bus.key==BBP?0:shadow;
}
int main(int argc,char **argv) {
    seed=atoi(argv[1]);
    shadow=seed<<14;
    B x[256];
    for(U i=0;i<256;i++) x[i]=seed*(i+1);
    const B *rec[]={x,x+32,x+64};
    assert(replay(rec));
}
#else
static U reg[0x32000/4],fault,waits,spi,agc,quiet,count,rounds;
static B win[4][256],addr[4],val[4];
#define R(a) reg[(a)/4]
// Second synthetic unit. Independent estimator replies from programmed values.
static B plant(U e) {
    if(rounds>=2313 && rounds<=2408) {
        U j=e>=138, code=(R(0x11908)>>(7+j*10))&1023;
        int x=code&512?(int)code-512:-(int)code;
        int target=j?-13:37;
        return (U)(x-target)>>(8*(2-(e-(j?138:129))));
    }
    int err;
    if(rounds<=129) err=(int)((R(0x1191c)>>8)&127)-19;
    else if(rounds<=258) err=(int)(R(0x11920)&127)-85;
    else if(rounds<=660) err=tx[4]+17;
    else if(rounds<=1062) err=tx[5]-9;
    else if(rounds<=1910) err=tx[0]-tx[2]+180;
    else if(rounds<=2312) err=tx[1]-131;
    else if(rounds<=2620) err=rx[0]-rx[2]-24;
    else err=rx[3]+8;
    return e==129?(B)((U)err>>8):e==130?(B)err:0;
}
static void emulate(void) {
    U a=bus.key,v=bus.value;
    U message[]={fault,bus.op,a,v};
    assert(fwrite(message,sizeof message,1,stdout)==1);
    assert(++count<3000000);
    if(bus.op==WAIT) { waits+=v; return; }
    if(bus.op==LOCK) { bus.reply=fault!=1; return; }
    if(bus.op==QUIET) { quiet++; bus.reply=fault!=2; return; }
    if(bus.op==SPI) {
        assert(a==(spi/2)*256+14-spi%2);
        if(spi<256 && spi%2) assert(((v>>9)&127)==bank((v>>21)&255));
        if(spi>=256 && spi<448 && !(spi%2)) assert((v>>12)==(fault==9?549+13*1024:512+512*1024));
        bus.reply=fault!=3 || spi!=511;
        spi++;
        return;
    }
    assert(a<sizeof reg && !(a&3));
    if(bus.op==READ) {
        bus.reply=R(a);
        if(a==PORT) {
            U cap=(R(CAP)>>19)&127,f=(R(CODE)>>5)&255;
            bus.reply=R(DET)&(1<<24)?(f+2*cap>=185?1<<18:1<<17):32|((R(MUX)&1023)<<7);
        }
        if(a==BBP && fault==4) bus.reply=1<<17;
        if(a==0x11960 && fault==5) bus.reply^=1;
        return;
    }
    if(a==0x2fd9c) { assert(agc<128 && v==ble_rf_agc[agc]); agc++; }
    if(a==BBP && (v&(1<<17))) {
        assert(R(a)==(v^(1<<17)));
        U r=(v>>8)&255;
        if(r>=200 && r<216) {
            U w=(r-200)/4,e=addr[w];
            if(r%4==1) addr[w]=v;
            if(r%4==2) val[w]=v;
            if(r%4==0 && (B)v==1) {
                win[w][e]=val[w];
                if(w==3 && e==22 && val[w]==3) rounds++;
            }
            if(r%4==3) {
                v=win[w][e];
                if(w==3 && e>=128) v=e==128?(fault==6?47:48):e==141 && fault==7;
                if(w==3 && fault==9 && e>=129 && e<=140) v=plant(e);
                if(agc && fault==10 && w==2 && e==98) v^=1;
                if(agc && fault==8 && w==2 && e==4) v^=1;
            }
        }
        v&=~(1<<17);
    }
    R(a)=v;
}
int main(void) {
    B x[]={11,11},pa[]={1,7,4,7,11,1,7},zero[20]={0};
    const B *rec[]={x,pa,zero};
    for(fault=0;fault<=10;fault++) {
        state=failed=waits=spi=agc=count=quiet=rounds=0;
        memset(reg,0,sizeof reg); memset(win,0,sizeof win);
        int ok=radio(1,rec);
        if(fault==0 || fault==2 || fault==9) {
            assert(!ok && spi==512 && agc==128 && rounds==2722 && waits==25997);
            if(fault==9) {
                assert(lo[0]==19 && lo[1]==85 && tx[0]==843 && tx[1]==131);
                assert(tx[4]==-17 && tx[5]==9 && rx[2]==231 && rx[3]==-8);
                assert(R(0x2fc08)==0x03100bfc && R(0x2fc10)==0x80f07f69);
            } else assert(lo[0]==64 && lo[1]==64 && tx[0]==1023 && tx[2]==1023);
            assert(radio(1,rec)<0);
            assert((radio(0,0)<0)==(fault==2));
            fprintf(stderr,"waits %u calls %u metrics %u\n",waits,count,rounds);
        } else assert(ok<0);
        assert(quiet==1 && !(R(0x11900)&(1<<23)) && !(R(CAP)&(3<<26)));
        if(fault && fault!=9) assert(state==3 && radio(1,rec)<0);
    }
}
#endif
