// RF-CALIBRATION §§3.5–4.6. Only ordinary RAM mailbox operations.
static U failed, bw, lo[2];
static int tx[6], rx[4];
static U window(U w,U e,int value) {
    U a=0xc800+w*1024;
    if (failed) return 0;
    if (bbp(a+256+e)) {
        if (value<0) {
            if (bbp(a+2) && bbp(a+0x10300) && idle(BBP,1<<17))
                return get(BBP)&255;
        } else if (bbp(a+512+(B)value) && bbp(a+1)) return 0;
    }
    failed=1;
    return 0;
}
#define DP(e,v) window(3,e,v)
static void attenuation(U on) {
    field(0x11920,15<<20,(on?10:6)<<20);
    field(0x11928,(3<<27)|(3<<13),((on?3:1)<<27)|(3<<13));
    field(0x11924,7<<28,5<<28);
    field(0x11910,15<<8,9<<8);
}
static void mode(U m) {
    // register byte offset, bit, enabled modes among RX, TX-cal and RX-cal.
    static const B flags[][3]={
        {0,23,13},{16,12,13},{16,27,13},{20,11,13},{20,18,13},{20,26,13},
        {24,0,13},{24,1,13},{4,15,1},{12,4,9},{12,5,9},{12,20,9},{56,26,9},
        {8,6,12},{24,19,12},{28,0,12},{28,4,12},{32,9,12},{36,5,12},
        {36,7,12},{36,8,12},{36,27,12},{40,12,12},{40,26,12},{56,27,12},
        {16,13,4},{44,14,4},{44,11,8},{8,29,8}
    };
    for(U i=0;i<sizeof flags/3;i++) {
        U bit=1u<<flags[i][1];
        field(0x11900+flags[i][0],bit,flags[i][2]&(1<<m)?bit:0);
    }
}
static void gain(U g) {
    const B *p=vga[g];
    field(0x11910,31<<22,(p[0]+8*p[1])<<22);
    field(0x11914,(63<<12)|(7<<5),((p[2]&7)<<15)|((p[2]>>4)<<12)|(p[3]<<5));
}
static void peak(void) {
    for(U g=0;g<=36 && !failed;g++) {
        gain(g);
        U value=0;
        for(U i=0;i<2;i++) {
            DP(23,130);
            pause_us(1000);
            value=DP(128,-1);
            DP(23,2);
        }
        if(value>47) { gain(g); return; }
    }
    failed=1;
}
static int component(U start,U n) {
    U v=0;
    for(U i=0;i<n;i++) v=v*256+DP(start+i,-1);
    return (int)(v<<(32-8*n))>>(32-8*n);
}
static U metric(U sel) {
    DP(21,1); DP(22,1); DP(21,3); DP(22,3);
    for(U i=0;i<32 && !failed;i++) {
        if(DP(141,-1)&3) continue;
        if(sel) return component(sel==1?129:138,3);
        int a=component(129,2);
        int b=component(132,2);
        return (U)(a*a)+(U)(b*b);
    }
    failed=1;
    return 0;
}
static U lowbits(U e,U old) {
    U v=e==97?0:old&240;
    for(U i=e==97?0:4;i<(e==97?4:6);i++) v|=(tx[i]&3)<<(2*(i%4));
    return v;
}
static void digital(U i,int x) {
    tx[i]=x;
    window(2,i+4,(B)((U)x>>2));
    U e=97+i/4;
    window(2,e,lowbits(e,window(2,e,-1)));
}
static void candidate(U axis,int x,U side) {
    if(axis<2) {
        lo[axis]=x;
        if(axis) field(0x11920,127,x);
        else field(0x1191c,127<<8,x<<8);
    } else if(axis<4) digital(axis+2,x);
    else if(axis==4) {
        digital(0,1023+(x<0?x:0));
        digital(2,1023-(x>0?x:0));
    } else if(axis==5) digital(side+1,x);
    else if(axis==6) {
        rx[0]=255+(x<0?x:0);
        rx[2]=255-(x>0?x:0);
        DP(9,rx[0]); DP(11,rx[2]);
    } else {
        rx[side+1]=x;
        DP(10+side,(B)x);
    }
}
static int sweep(U axis,U side) {
    static const H span[]={127,127,200,200,423,200,105,50};
    int bound=span[axis], best=axis<2?64:0;
    candidate(axis,best,side);
    U score=metric(0);
    for(int i=axis<2?0:-bound;i<=bound && !failed;i++) {
        int x=axis==2 || axis==3?(signed char)i:i;
        candidate(axis,x,side);
        U s=metric(0);
        if(s<score) { score=s; best=x; }
    }
    candidate(axis,best,side);
    return best;
}
static void reset_phy(void) {
    put(0x31004,12);
    if(!bbp(0x1600)||!bbp(0x1531)||!bbp(0x1530)||!bbp(0x1900)) failed=1;
}
static void loopback(U stage) {
    reset_phy();
    window(0,21,0); window(0,20,0);
    for(U i=64;i<=65;i++) window(0,i,window(0,i,-1)&127);
    window(0,40,0); window(0,39,5);
    if(!bbp(0x10400)||!idle(BBP,1<<17)||!bbp(0x400|(get(BBP)&231))) failed=1;
    reset_phy();
    put(0x31004,12);
    if(!bbp(0x1918)) failed=1;
    window(2,0,3); window(2,95,16);
    if(stage!=1) {
        window(2,1,20); window(2,2,0); window(2,3,stage?17:0);
    }
    DP(0,62);
    if(stage==1) { DP(27,56); DP(8,192); }
    if(stage!=2) DP(19,stage?0:30);
    DP(20,56); DP(20,stage==2?4:52);
    if(stage==2) DP(19,30);
}
static void offset(U g,U j,int x) {
    U shift=7+j*10;
    dc[g][j]=x<0?-x:512+x;
    field(0x11908,1023<<shift,dc[g][j]<<shift);
}
static int measure_unit(void) {
    if(!tune()) return 0;
    bw=get(0x1195c);
    if(bw!=get(0x11960)) return 0;
    mode(2); attenuation(1); loopback(0);
    for(U i=0;i<6;i++) digital(i,i==0||i==2?1023:0);
    candidate(0,64,0); candidate(1,64,0);
    peak();
    sweep(0,0); sweep(1,0);
    peak();
    sweep(2,0); sweep(3,0);
    DP(19,60);
    int balance=sweep(4,0);
    sweep(5,balance<0?0:2);
    if(failed) return 0;
    field(0x11914,31,0); mode(0); field(0x11904,32768,0);
    loopback(1); gain(40);
    for(U g=0;g<4 && !failed;g++) {
        field(0x1190c,192,g?64:0);
        field(0x11910,0xf7f,g<2?127:g==2?0x345:0x90e);
        int x[2]={0,0};
        offset(g,0,0); offset(g,1,0);
        for(int k=0;k<12;k++) for(U j=0;j<2;j++) {
            int s=k<8?256>>k:1, v=(int)metric(j+1);
            if(v>0 && x[j]>-510) x[j]-=s;
            if(v<0 && x[j]<510) x[j]+=s;
            offset(g,j,x[j]);
        }
        offset(g,0,x[0]); offset(g,1,x[1]);
    }
    if(failed) return 0;
    field(0x11914,31,25); mode(3); attenuation(0);
    loopback(2);
    candidate(6,0,0); candidate(7,0,0); candidate(7,0,2);
    peak();
    balance=sweep(6,0);
    sweep(7,balance<0?0:2);
    mode(0);
    return !failed;
}
