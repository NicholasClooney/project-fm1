// All addresses are message fields in ordinary RAM. No MMIO or IRQ ABI.
typedef unsigned int U;
typedef unsigned short H;
typedef unsigned char B;
enum { READ, WRITE, WAIT };
static volatile struct { U op, key, value, reply; } bus;
#ifdef TEST
static void emulate(void);
#endif
static U request(U op, U key, U value) {
    bus.key = key;
    bus.value = value;
    bus.op = op;
#ifdef TEST
    emulate();
#endif
    return bus.reply;
}
static U get(U key) { return request(READ, key, 0); }
static void put(U key, U x) { request(WRITE, key, x); }
static void field(U key, U mask, U x) { put(key, (get(key) & ~mask) | x); }
static int idle(U key, U bits) {
    for (U n = 0; n < 32; n++)
        if (!(get(key) & bits)) return 1;
    return 0;
}

#ifndef SERVICE_ONLY
// RF-CALIBRATION §§2, 3.2. Comparator flag names are deliberately numeric.
enum { FRAC=0x11934, CAP=0x11938, CODE=0x1193c, DET=0x11940,
       MUX=0x11968, PORT=0x11978, BBP=0x3101c };
static B limits[48];
static void pause_us(U us) { request(WAIT, 0, us); }
static void restart(void) {
    field(CAP, 1<<16, 0);
    field(CAP, 1<<18, 0);
    field(FRAC, 1<<24, 0);
    pause_us(5);
    field(CAP, 1<<16, 1<<16);
    pause_us(5);
    field(FRAC, 1<<24, 1<<24);
    field(CAP, 1<<18, 1<<18);
    pause_us(100);
}
static U detector(void) {
    field(MUX, 0xf0000000, 1<<28);
    for (U i=0; i<8; ++i) put(PORT, 1);
    put(PORT, 0);
    return get(PORT);
}
static void select_bank(U cap, U freq) {
    field(CODE, 255<<5, freq<<5);
    field(CAP, 127<<19, cap<<19);
}
static U sample(U cap, U freq) {
    select_bank(cap, freq);
    restart();
    U v = detector();
    return ((v>>18)&1) | ((v>>16)&2);
}
static U bank(U freq) {
    U i=1;
    while (i<48 && limits[i]<=freq) ++i;
    return limits[47] + 1 - i;
}
static int scan(void) {
    field(DET, 1<<24, 1<<24);
    U mid;
    for (mid=7; mid<120; mid+=16) {
        U a=sample(mid,73);
        U b=sample(mid-7,73);
        U c=sample(mid+8,73);
        if (a!=b || a!=c) break;
    }
    if (mid<39 || mid>=120) return 0; // no usable 48-bank span
    U top=mid|15, lo=73, prev=73;
    limits[47]=top;
    for (U i=0; i<47; ++i) {
        U f=lo;
        for (;;) {
            U r=sample(top-i,f);
            if (r==2) lo=f;
            if (r==1 || f==171) break;
            ++f;
        }
        limits[i]=(prev+lo-3)>>1;
        prev=f;
    }
    select_bank(bank(121),121);
    field(DET, 1<<24, 0);
    field(CAP,4095,101);
    field(FRAC,0xeffffff,0xc00000);
    field(DET,193,1);
    field(CODE,(15<<18)|(7<<27),(9<<18)|(2<<27));
    put(0x11954,0x02822520);
    restart();
    field(CAP,1<<18,0);
    pause_us(80);
    field(CAP,1<<18,1<<18);
    return 1;
}

// RF-CALIBRATION §4.1b, with a synthetic finite read budget.
static int tune(void) {
    static const H code[] = {0x1fc,0x122,0xa0};
    field(0x11904,15<<8,8<<8);
    field(0x11950,1<<27,1<<27);
    U result=255;
    for (U i=0; i<3; ++i) {
        field(MUX,0xffffff,(15<<11)|code[i]);
        field(MUX,1,1);
        U v=0;
        for (U j=0; j<32 && !(v&32); ++j) v=detector();
        field(MUX,1,0);
        if (!(v&32)) return 0;
        result |= ((v>>8)&255) << (8*i+8);
    }
    field(0x11950,1<<27,0);
    U trim=(result>>16)&255;
    field(0x11920,255<<10,trim<<10);
    field(0x11910,255<<14,trim<<14);
    put(0x1195c,result);
    put(0x11960,result);
    return 1;
}

// RF-CALIBRATION §§3.5, 4.1, 5. Read existing synthetic D values.
static int bbp(U cmd) {
    if (!idle(BBP,1<<17)) return 0;
    put(BBP,0x80000|cmd);
    put(BBP,0xa0000|cmd);
    return 1;
}
static int compensation(void) {
    B d[8];
    for (U i=0; i<8; ++i) {
        U addr=i<6 ? i+4 : i+0x5b;
        if (!bbp(0xd100|addr) || !bbp(0xd002) || !bbp(0x1d300) ||
            !idle(BBP,1<<17)) return 0;
        d[i]=get(BBP)&255;
    }
    int x[6];
    for (U i=0; i<6; ++i) {
        int a=(d[i]<<2) | ((d[6+i/4]>>((i&3)*2))&3);
        x[i]=(i!=0 && i!=2 && a>=512) ? a-1024 : a;
    }
    U phase=(-(x[1]+x[3])/8)&255;
    field(0x2fc10,0xffffff,(x[0]>>3)|(x[2]>>3<<8)|(phase<<16));
    field(0x2fc08,0xfffff,((x[4]/4)&1023)|(((x[5]/4)&1023)<<10));
    return 1;
}
// RF-CALIBRATION §6. The harness supplies each pair and four RX DC pairs.
// No captured LUT. PA fields and SPI transfer are outside this measurement.
static volatile U words[2], dc[4][2];
static int patch(U i) {
    if (i<128) {
        U w=words[1];
        if (limits[47]<47 || (w&(127<<9))) return -1;
        words[1]=w|(bank((w>>21)&255)<<9);
    } else if (i<224) {
        U group=(i>=133)+(i>=180)+(i>=186);
        U a=dc[group][0], b=dc[group][1];
        if ((a|b)>1023) return -1;
        words[0]=(words[0]&4095)|(a<<12)|(b<<22);
    } else return -1;
    return 0;
}
static int calibration(void) {
    put(0x31004,12);
    return bbp(0x1600) && bbp(0x1531) && bbp(0x1530) && bbp(0x1900)
        && idle(BBP,1<<17) && scan() && tune() && compensation();
}
#endif

#ifndef CAL_ONLY
// BLE-HW-FACTS §§2–5,8. Little-endian synthetic SRAM, one connection.
static _Alignas(4) volatile H ram[754];
static volatile U channels[81][3];
static B held;
#define CTRL(off) ram[(64+(off))/2]
static void column(U n,U value) {
    put(0x28020,value);
    put(0x2801c,(n<<10)|5);
}
static void setup(void) {
    for (U i=0; i<81; ++i) {
        channels[i][0]=i*257;
        channels[i][1]=0;
        channels[i][2]=0;
    }
    put(0x2fc88,0x6000); // synthetic identifiers, never pointer casts
    field(0x2fc80,1,1);
    put(0x28000,1);
    put(0x28034,0xa01);
    for (U i=0; i<754; ++i) ram[i]=0;
    put(0x2fc84,0x7000);
    put(0x2fcbc,0x7000+1508);
    field(0x28000,0,0x2000);
    field(0x28000,0,0x4000);
    field(0x28000,16,0);
    field(0x28008,1023,70);
    field(0x28008,0,0xf000);
    put(0x2800c,70);
    put(0x28010,0x3e3e);
    put(0x28014,30);
    put(0x28018,0x1414);
    for (U i=0; i<17; ++i) column(i,0);
    column(14,0);
    put(0x28028,0);
    ram[0]=0x8040;
    CTRL(0x12)=0x3d0;
    CTRL(0x14)=0x4e4;
    CTRL(0x1e)=0x198;
    CTRL(0x20)=0x2b4;
    CTRL(0x36)=255;
    CTRL(0x64)=0x101;
    CTRL(0x1c)=4;
    held=0;
    put(0x2802c,0x101);
    put(0x28028,0x101);
}
static int service(B *data, U capacity, int advertising) {
    U pending=get(0x28030)&get(0x28028)&257;
    U length=0;
    if (pending&256) {
        put(0x2802c,256);
        U toggle=CTRL(16)&1, full=CTRL(0x66);
        if ((CTRL(16)&1)!=toggle) return -1;
        U slot=advertising ? toggle^1 : toggle;
        if (!advertising && !(full&(1<<(slot*8)))) slot^=1;
        U mark=1<<(slot*8);
        if (!advertising && (full&257)!=mark) return -1;
        if ((CTRL(0x38+2*slot)&15)!=1) return -1;
        length=CTRL((advertising?0x26:0x2a)+2*slot)>>8;
        if (length>capacity || (length && !data)) return -1;
        volatile B *src=(volatile B *)ram+(slot?0x2b4:0x198);
        for (U i=0; i<length; ++i) data[i]=src[i];
        if ((CTRL(16)&1)!=toggle) return -1;
        if (!advertising) {
            ((volatile B *)ram)[64+0x66+slot]&=254;
            U empty=CTRL(0x64);
            held &= ~((empty&1)|((empty>>7)&2));
        }
    }
    if (pending&1) put(0x2802c,1);
    if (get(0x28050)&get(0x2804c)&1) {
        field(0x2804c,0,256);
        return -1;
    }
    if (get(0x28038)&128) put(0x28038,64);
    return length;
}
static int send(const B *data,U n,U llid) {
    if (!n || n>251 || !data || !llid || llid>3) return -1;
    U slot=CTRL(14)&1, empty=CTRL(0x64);
    if ((CTRL(14)&1)!=slot || CTRL(0x64)!=empty) return -1;
    if (!(empty&(1<<(8*slot)))) slot^=1;
    if (!(empty&(1<<(8*slot))) || (held&(1<<slot))) return -1;
    volatile B *dst=(volatile B *)ram+(slot?0x4e4:0x3d0);
    for (U i=0; i<n; ++i) dst[i]=data[i];
    CTRL(0x16+2*slot)=0;
    CTRL(0x1a+2*slot)=(n<<8)|llid|(CTRL(0x1a+2*slot)&4);
    CTRL(0x62)&=~64;
    held|=1<<slot;
    ((volatile B *)ram)[64+0x64+slot]&=254;
    return slot;
}
static int stop(void) {
    column(14,0);
    put(0x28028,0);
    put(0x2804c,256);
    put(0x2802c,257);
    if (!idle(0x28038,2)) return -1;
    put(0x2802c,257);
    return ((get(0x28030)&257)|(get(0x28050)&1)|(get(0x28038)&130)) ? -1 : 0;
}
#endif

int probe(U command,B *data,U n,U arg) {
#ifndef CAL_ONLY
    if (command==1) { setup(); return 0; }
    if (command==2) return service(data,n,arg);
    if (command==3) return send(data,n,arg);
    if (command==4) return stop();
#endif
#ifndef SERVICE_ONLY
    if (command==5) return patch(arg);
    if (!command) return calibration() ? 0 : -1;
#endif
    return -1;
}
