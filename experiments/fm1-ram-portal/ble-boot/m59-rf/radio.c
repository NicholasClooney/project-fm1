// Offline only. Pinned immutable program, never takes external bytecode.
#ifndef COMBINED
#define CAL_ONLY
#endif
#include "../m53-boot/rf-study/bus.c"
#include "tables.h"
#include "cal.h"

#ifndef TRACE
#define TRACE(tag,a,b,c) ((void)0)
#endif
enum { SPI=3, LOCK, QUIET };
static U halfword(const B *p) { return p[0]+256*p[1]; }
static U word(const B *p) { return halfword(p)+(halfword(p+2)<<16); }
static U calibrated(U a,U v) {
    U b=(bw>>16)&255;
    if(a==0x11908) return (v&~(0xfffff<<7))|(dc[3][0]<<7)|(dc[3][1]<<17);
    if(a==0x1191c) return (v&~0x7f00)|(lo[0]<<8);
    if(a==0x11920) return (v&~0x3fc7f)|lo[1]|(b<<10);
    if(a==0x11910) return (v&~0x3fc000)|(b<<14);
    return a==0x1195c || a==0x11960?bw:v;
}
static U corrected(U w,U e,U v) {
    if(w==3 && e>=9 && e<=12) return (B)rx[e-9];
    if(w==2 && e>=4 && e<=9) return (B)((U)tx[e-4]>>2);
    if(w==2 && (e==97 || e==98)) return lowbits(e,v);
    return v;
}
static void emit(U w,U e,U v) {
    TRACE("win",w,e,v);
    window(w,e,(B)v);
}
#ifndef REFERENCE
static void ramp(void) {
    for(U i=0;i<128 && !failed;i++) {
        H v=(i-10)*8;
        emit(0,47,i); emit(0,43,(B)(i<83?i-20:63)); emit(0,78,i);
        emit(0,84,(B)v); emit(0,85,v>>8); emit(0,47,128+i);
    }
}
#endif
static const B *upload(const B *p) {
    const B *a=p+6,*b=a+4*p[4],*idx=b+4*p[5];
    U x=0,y=0;
    for(U i=0;i<256;i++) {
        x+=word(a+4 * *idx++);
        y+=word(b+4 * *idx++);
        words[0]=x; words[1]=y;
#ifdef MOCK
        if(i<128) words[1]^=seed;
        else if(i<224) words[0]^=seed;
#else
        if(i<128) words[1]&=~(127<<9); // remove captured emulator bank
        if(i<224 && patch(i)) return 0;
#endif
        for(U j=0;j<2;j++) {
            TRACE("spi",i,p[j],words[j]);
            if(!request(SPI,i*256+p[j],words[j])) return 0;
        }
    }
    return idx;
}
static int replay(const B *const rec[]) {
    const B *p=program,*resume=0,*end=0;
    U last=0,scanned=0,trimmed=0,group=0,band=0;
    while(!failed) {
        if(p==end) { p=resume; end=0; }
        U op=*p++;
        if(op==255) return scanned && trimmed && group==13;
        if(op==0x90) {
            group=*p++;
            TRACE("section",group,0,0);
        } else if(op==0x8c) {
            TRACE("delay",halfword(p),0,0);
            pause_us(halfword(p)); p+=2;
        } else if(op==0x8d) {
            TRACE("scan",0,0,0);
#ifdef MOCK
            band=seed&127;
#else
            if(!scan() || !request(LOCK,0,0)) return 0;
            band=bank(121);
#endif
            scanned=1; p+=4;
        } else if(op==0x8e) {
            resume=p+4;
            end=program+halfword(p)+halfword(p+2);
            p=program+halfword(p);
        } else if(op==0x8f) p+=2; // omitted readback loop
        else if(op==0x91) {
            if(!trimmed || !(p=upload(p))) return 0;
        } else if(op==0x92) {
#ifdef REFERENCE
            U w=*p++,n=*p++;
            const B *entries=p;
            p+=n;
            U rows=*p++;
            while(rows--) for(U j=0;j<n;j++) emit(w,entries[j],*p++);
#else
            ramp();
#endif
        }
        else if(op>=0x94 && op<=0x97) {
            U e=*p++,n=*p++;
            while(n--) emit(op&3,e++,*p++);
        } else if(op==0x88) {
            TRACE("bbp",p[0],p[1],0);
            if(!bbp(p[0]*256+p[1])) return 0;
            p+=2;
        } else if(op>=0x84 && op<=0x87) {
            TRACE("readwin",op&3,*p,0);
#ifdef MOCK
            last=seed++&255;
#else
            last=window(op&3,*p,-1);
#endif
            p++;
        } else {
            const B *start=p;
            U live=0,rmw=0;
            while(op==0x8b) {
                live|=ble_rf_fields[4*p[0]]==3;
                rmw|=p[1]&1;
                p+=2; op=*p++;
            }
            if(op>0x83) return 0;
            U reg=op<128,a=reg?ble_rf_addr[op]:p[0];
            U v=reg?word(p):rmw?last:p[1];
            if(reg && a==0x11900) v=(v&~16384)|(get(a)&16384);
            for(const B *q=start;q<p;q+=3) {
                const B *f=ble_rf_fields+4 * *q;
                if(f[0]==3) continue;
                U x=rec[f[0]][f[1]],s=f[2];
                if(f[3]&128) { if(x) v=x; }
                else {
                    U mask=((1u<<f[3])-1)<<s;
                    v=(v&~mask)|((x<<s)&mask);
                }
            }
            if(live) {
                if(!trimmed) {
                    TRACE("trim",0,0,0);
#ifndef MOCK
                    if(!scanned || !measure_unit()) return 0;
#endif
                    trimmed=1;
                }
#ifdef MOCK
                v^=seed;
                if(!reg) v&=255;
#else
                v=reg?calibrated(a,v):corrected(op&3,a,v);
#endif
            }
            if(reg) {
                if(scanned && a==CAP) v=(v&~(127<<19))|(band<<19);
                TRACE(group==5?"burst":"reg",a,v,0);
                put(a,v); p+=4;
            } else { emit(op&3,a,v); p+=2; }
        }
    }
    return 0;
}
#ifdef COMBINED
#define pll channels
#else
static volatile U pll[81][3];
#endif
static int analog(void) {
    field(0x10010,3<<14,0); pause_us(100);
    field(0x14000,128,128); pause_us(100);
    field(0x14000,31<<16,12<<16); pause_us(100);
    field(0x14000,1,1); pause_us(100);
    field(0x2fc40,1024,1024); put(0x20000,0xc0000000);
    put(0x2fc40,65535); put(0x2fc40,0xfcfd);
    put(0x2fc78,15); put(0x2fc78,1023);
    for(U i=0;i<81;i++) {
        pll[i][0]=257*i; pll[i][1]=0; pll[i][2]=0;
    }
    put(0x2fc88,0x6000); // M53 synthetic token
    put(0x2fd98,0);
    for(U i=0;i<128;i++) put(0x2fd9c,ble_rf_agc[i]);
    put(0x2fc20,0);
    static const U config[]={0xf0000,0x1872bf14,0x1872bf55,0x1872bf00,0,0};
    for(U i=0;i<6;i++) put(0x2fd80+4*i,config[i]);
    put(0x2fd80,0xf0001); field(0x2fc7c,1,1); put(0x2fc48,185);
    static const U base[]={0xffd144,0x4e143cdf,0x03100000,0x80808080,0x80008080,
                           128,0,0,0x36555537,0x34041,0x5c000};
    for(U i=0;i<11;i++) put(0x2fc00+4*i,base[i]);
    for(U i=4;i<=9;i++)
        if(window(2,i,-1)!=corrected(2,i,0)) return 0;
    if(window(2,97,-1)!=lowbits(97,0) ||
       (window(2,98,-1)&15)!=lowbits(98,0) ||
       failed || !compensation()) return 0;
    put(0x2fc98,0x02360236); put(0x2fc9c,0x36360008); put(0x2fca0,0x3636);
    return 1;
}
static U state;
int radio(U start,const B *const rec[]) {
    if(state==3 || start==state) return -1;
    if(start && (!rec || !rec[0] || !rec[1] || !rec[2])) return -1;
    if(start && replay(rec)) {
        attenuation(0);
        if(analog()) { state=1; return 0; }
    }
    mode(5); // synthesizer only. No evidence of full power down.
    U quiet=request(QUIET,0,0);
    state=start || !quiet?3:0;
    return state?-1:0;
}

int entry(U cmd,const B *const rec[],B *data,U n,U arg) {
#ifdef COMBINED
    if(cmd<6) return probe(cmd,data,n,arg);
#endif
    return cmd==6 || cmd==7 ? radio(cmd==6,rec) : -1;
}
