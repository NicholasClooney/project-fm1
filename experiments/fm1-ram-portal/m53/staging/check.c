#include <assert.h>
#include <stdio.h>
#include "stage.c"
#include "../rf-study/unpack.c"

static uint8_t fixture[LENGTH], changed[LENGTH];

static bool event(unsigned op, uint64_t now) {
    return run(&(Event){.op=op,.now=now,.epoch=9,.confirmed=true});
}

static bool begin(unsigned n) {
    epoch = phase = elapsed = calls = entry = lsb = 0; // fresh synthetic reset
    memset(image, 0xa5, LENGTH);
    return run(&(Event){.op=BEGIN,.epoch=9,.length=n});
}

static void start(void) {
    assert(begin(LENGTH) && event(TX_DONE,0));
    assert(run(&(Event){.op=CONNECT,.epoch=9,.now=10,.interval=8,.timeout=80,.map=5,.hop=5}));
}

static void packet(uint8_t *p, unsigned n) {
    uint64_t now = state.next;
    p[0] |= state.expected << 3 | (state.sn ^ state.pending) << 2;
    assert(event(TICK,now));
    assert(run(&(Event){.op=RX,.epoch=9,.now=now,.packet=p,.length=n}));
    assert(event(TX_DONE,now));
}

static void write_chunk(uint32_t at, const uint8_t *bytes, bool accept) {
    uint8_t p[29] = {2,27,23,0,4,0,18,3,0,at,at>>8,at>>16,at>>24};
    memcpy(p+13,bytes,16);
    packet(p,sizeof p);
    if (accept) assert(state.tx_len == 7 && state.tx[6] == 19);
    else assert(state.tx_len == 11 && state.tx[6] == 1 && state.tx[10] == 128);
}

static void load(const uint8_t *src) {
    start();
    for (unsigned i=0; i<LENGTH; i+=16) {
        write_chunk(i,src+i,true);
        if (i == 65552) {
            write_chunk(i,src+i,true);
            uint8_t other[16];
            memcpy(other,src+i,16);
            other[8] ^= 1;
            write_chunk(i,other,false);
            write_chunk(16,src+i,false);
            write_chunk(UINT32_MAX,src+i,false);
            assert(image[i+16] == 0xa5);
        }
        assert(state.offset == i+16);
    }
    assert(!memcmp(image,src,LENGTH));
    packet((uint8_t[]){1,0},2);
}

static void advance(unsigned stop) {
    for (unsigned i=STOP_INPUT; i<stop; ++i) assert(event(i,i));
}

static void refused(void) {
    assert(!calls && !state.stage && state.aborted && !state.offset);
    assert(!event(SPY,SPY) && !calls);
}

static void test(void) {
    assert(!begin(15) && !begin(LENGTH-1) && !begin(LENGTH+1) && !begin(UINT32_MAX));
    start();
    write_chunk(0,fixture,true);
    assert(!event(ABORT,0));
    refused();
    start();
    assert(!event(TICK,state.deadline));
    refused();
    start();
    assert(!event(STOP_INPUT,0));
    refused();
    start();
    budget = 1;
    assert(event(TICK,10) && !event(TX_DONE,10));
    refused();
    load(fixture);
    advance(SYNC);
    assert(!event(RX,0));
    refused();
    load(fixture);
    advance(SYNC);
    assert(!run(&(Event){.op=SYNC,.epoch=9,.now=SYNC,.confirmed=true,.fault=true}));
    refused();
    load(fixture);
    advance(SPY+1);
    assert(calls == 1 && entry == 0x01c30000 && lsb == 60);
    assert(!event(SPY,SPY) && calls == 1 && !state.stage);
    for (unsigned i=STOP_INPUT; i<=SPY; ++i) {
        load(fixture);
        advance(i);
        assert(!run(&(Event){.op=i,.epoch=9,.now=i}));
        refused();
    }
    load(fixture);
    assert(!event(STOP_SCHEDULE,0));
    refused();
    load(fixture);
    assert(!event(STOP_INPUT,500));
    refused();
    load(fixture);
    assert(!run(&(Event){.op=STOP_INPUT,.epoch=8,.confirmed=true}));
    refused();
    load(fixture);
    advance(SPY);
    image[0] ^= 1;
    assert(!event(SPY,SPY));
    refused();
    for (unsigned i=1; i<=8; ++i) {
        load(fixture);
        image[LENGTH-i] ^= 1;
        advance(VALIDATE);
        assert(!event(VALIDATE,VALIDATE));
        refused();
    }
    load(changed); // different body with correct recomputed CRC
    advance(VALIDATE);
    assert(!event(VALIDATE,VALIDATE));
    refused();
}

static unsigned read_bytes(char *path, uint8_t *dst, unsigned n) {
    FILE *f = fopen(path,"rb");
    assert(f);
    unsigned got = fread(dst,1,n,f);
    assert(feof(f) || fgetc(f)==EOF);
    fclose(f);
    return got;
}

int main(int argc, char **argv) {
    assert(argc == 5);
    assert(read_bytes(argv[1],fixture,LENGTH)==LENGTH);
    assert(read_bytes(argv[2],changed,LENGTH)==LENGTH);
    test();
    uint8_t src[8192], dst[8192], ref[8192];
    unsigned n = read_bytes(argv[3],src,sizeof src);
    unsigned size = read_bytes(argv[4],ref,sizeof ref);
    assert(unpack(src,n,dst,size) && !memcmp(dst,ref,size));
    src[4] ^= 1;
    assert(!unpack(src,n,dst,size));
    puts("PASS APP1 and packed round trip");
}
