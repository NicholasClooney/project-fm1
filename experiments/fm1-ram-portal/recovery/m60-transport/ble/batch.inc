// Included in the M57 host harness. No target sender or real radio.
static void command(uint32_t at, const uint8_t *data) {
    uint8_t p[29] = {2,27,23,0,4,0,0x52,3,0,at,at>>8,at>>16,at>>24};
    memcpy(p+13,data,16);
    packet(p,sizeof p);
    assert(state.tx_len == 2);
}

static bool window(unsigned base, const uint8_t *src, unsigned drop_attempts) {
    for (unsigned attempt=0; attempt<3; ++attempt) {
        for (unsigned j=0; j<112; j+=16) {
            if (attempt < drop_attempts && j == 32) continue;
            command(base+j,src+base+j);
        }
        write_chunk(base+112,src+base+112,attempt >= drop_attempts);
        if (state.tx[6] == 19) return true;
        assert(state.offset == base+32);
    }
    return event(ABORT,0);
}

static void transfer(const uint8_t *src, bool faults) {
    start();
    for (unsigned i=0; i<LENGTH; i+=128) {
        assert(window(i,src,faults && i==65536));
        assert(state.offset == i+128);
        if (faults && i==65536) {
            write_chunk(i+112,src+i+112,true);
            write_chunk(i+112,src,false);
            command(0,src+1);
            command(UINT32_MAX,src);
            assert(state.offset == i+128);
        }
    }
    assert(!memcmp(image,src,LENGTH));
    if (!faults) assert(state.next == 10+8*5632);
    packet((uint8_t[]){1,0},2);
}

static void test(void) {
    start();
    assert(!window(0,fixture,3));
    refused();
    start();
    command(0,fixture);
    assert(!event(TICK,state.deadline));
    refused();

    start();
    for (unsigned i=0; i<112; i+=16) command(i,fixture+i);
    command(112,fixture+112);
    command(128,fixture+128);
    assert(state.offset == 112);
    write_chunk(112,fixture+112,true);
    // Withhold NESN. The checkpoint stays pending and stalls the next slot.
    uint64_t now = state.next;
    uint8_t p[29] = {2,27,23,0,4,0,0x52,3,0,128};
    memcpy(p+13,fixture+128,16);
    p[0] |= state.expected<<3 | state.sn<<2;
    assert(event(TICK,now));
    assert(run(&(Event){.op=RX,.epoch=9,.now=now,.packet=p,.length=29}));
    assert(state.offset == 128 && state.tx_len == 7 && state.tx[6] == 19);
    assert(event(TX_DONE,now));
    command(128,fixture+128);
    assert(state.offset == 144);
    now = state.next;
    p[0] = 2 | state.expected<<3 | (state.sn^1)<<2;
    p[13] ^= 1;
    assert(event(TICK,now));
    assert(!run(&(Event){.op=RX,.epoch=9,.now=now,.packet=p,.length=29}));
    assert(!memcmp(image,fixture,144));
    refused();

    transfer(fixture,true);
    advance(SPY+1);
    assert(calls == 1 && entry == 0x01c30000 && lsb == 60);
    transfer(changed,false);
    advance(VALIDATE);
    assert(!event(VALIDATE,VALIDATE));
    refused();
    transfer(fixture,false);
    advance(SPY);
    image[65536] ^= 1;
    assert(!event(SPY,SPY));
    refused();
}
