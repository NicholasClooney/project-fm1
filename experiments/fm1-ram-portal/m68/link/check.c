#include <assert.h>
#include <stdio.h>
#include "full.c"

int m61_rf(unsigned start, const unsigned char *const rec[]) {
    (void)start;
    (void)rec;
    assert(0);
    return -1;
}

static unsigned now, channel, anchor, event_no, sn, nesn, fail_reg, uploads;
static unsigned accesses;
static ll_packet reply;
static uint8_t fixture[LENGTH];

static int access_mock(void *ctx, unsigned write, unsigned reg, unsigned *word) {
    ++accesses;
    assert(ctx == &now);
    if (reg == fail_reg) return 0;
    if (!write) *word = reg == 0x10804 ? now : 0;
    else if (reg == 0x28020) channel = *word - 0x2000;
    else if (reg == 0x1402c) {
        assert(*word == 42);
        uploads++;
    }
    return 1;
}

static void open_link(unsigned start) {
    phase = epoch = elapsed = calls = 0;
    now = start;
    sn = nesn = event_no = fail_reg = uploads = 0;
    assert(!bridge_start((M61IO){access_mock, &now, 0}, 14, 42));
    assert(uploads == 1 && bridge_step(NULL, &reply) == 1);
    assert(channel == 37 && reply.len == 11 && reply.pdu[0] == 0x40);
    now += 654;
    ll_packet request = {.aa=0x8e89bed6, .crc=0x555555, .channel=37, .at=now,
        .len=36, .pdu={0x85,34, 9,8,7,6,5,4, 1,2,3,4,5,0xc0,
                      0x78,0x56,0x34,0x12, 1,2,3, 1,0,0, 8,0, 0,0, 10,0,
                      255,255,255,255,31,5}};
    assert(!bridge_step(&request, &reply) && channel == 5);
    anchor = now + 1250;
}

// Independent central clock, channel sequence and ACK bits.
static void exchange(const uint8_t *att, unsigned n, int lost) {
    unsigned ch = (++event_no * 5) % 37;
    unsigned size = n ? n+4 : 0;
    now = anchor + 80 + 8*size;
    anchor += 10000;
    ll_packet packet = {.aa=0x12345678, .crc=0x030201, .channel=ch, .at=now,
        .len=size+2, .pdu={(n ? 2 : 1) | sn<<3 | nesn<<2, size, n,0,4,0}};
    if (n) memcpy(packet.pdu+6, att, n);
    assert(bridge_step(&packet, &reply) == 1);
    assert(channel == ch && reply.channel == ch && reply.at == now+150);
    assert(reply.aa == packet.aa && reply.crc == packet.crc);
    assert(reply.len == reply.pdu[1]+2 && ((reply.pdu[0]>>3)&1) == nesn);
    if (!lost) {
        sn ^= 1;
        assert(((reply.pdu[0]>>2)&1) == sn);
        nesn ^= 1;
    }
}

static void transaction(uint8_t *att, unsigned n, unsigned op, unsigned length) {
    exchange(att,n,0);
    assert(reply.len == 2);
    exchange(NULL,0,0);
    assert(reply.len == length+6 && reply.pdu[2] == length && !reply.pdu[3]);
    assert(reply.pdu[4] == 4 && !reply.pdu[5] && reply.pdu[6] == op);
}

static void transfer(unsigned start) {
    open_link(start);
    transaction((uint8_t[]){2,23,0},3,3,3);
    transaction((uint8_t[]){16,1,0,255,255,0,40},7,17,22);
    transaction((uint8_t[]){8,1,0,255,255,3,40},7,9,23);
    assert(reply.pdu[11] == 3);
    transaction((uint8_t[]){18,3,0,1,0,0,0,42},8,1,5);
    assert(reply.pdu[10] == 128 && !state.offset);
    for (unsigned i=0; i<LENGTH; i+=16) {
        uint8_t write[23] = {18,3,0,i,i>>8,i>>16,i>>24};
        memcpy(write+7,fixture+i,16);
        if (!i) {
            exchange(write,23,1);
            unsigned remaining = budget;
            exchange(write,23,0);
            assert(budget == remaining && reply.len == 2);
            exchange(NULL,0,1);
            assert(reply.len == 7 && reply.pdu[6] == 19);
            exchange(NULL,0,0);
            assert(reply.len == 7 && reply.pdu[6] == 19 && budget == remaining);
        } else transaction(write,23,19,1);
        assert(state.offset == i+16);
    }
    assert(!memcmp(image,fixture,LENGTH) && !calls);
}

static void rejected_restart(void) {
    unsigned before = accesses;
    assert(bridge_start((M61IO){access_mock, &now, 0}, 14, 42) == -1);
    assert(accesses == before && uploads == 1 && !air.connected && !state.stage);
}

static void termination(void) {
    open_link(0);
    now = anchor + 96;
    ll_packet end = {.aa=0x12345678, .crc=0x030201, .channel=5, .at=now,
                     .len=4, .pdu={3,2,2,0x13}};
    assert(bridge_step(&end,&reply) == 2);
    assert(reply.at == 2150 && reply.channel == 5 && reply.aa == end.aa &&
           reply.crc == end.crc && reply.len == 2 && reply.pdu[0] == 5 && !reply.pdu[1]);
    assert(state.aborted && !state.stage && !air.connected && !calls);
    unsigned before = accesses;
    assert(bridge_step(NULL,&reply) == -1);
    assert(bridge_stop(STOP_INPUT,7,255,0) == -1 && !calls && accesses == before);
    rejected_restart();
}

static unsigned shutdown_at(unsigned start, unsigned delay, int fault) {
    transfer(start);
    exchange(NULL,0,0);
    unsigned ack = now, before = accesses;
    assert(air.deadline == ack + 100000);
    now += delay;
    if (fault) fail_reg = 0x10804;
    int result = bridge_stop(STOP_INPUT,7,255,0);
    assert(accesses == before + 1);
    if (fault || delay >= 100000) {
        assert(result == -1 && !air.connected && !state.stage && state.aborted && !calls);
        assert(bridge_stop(STOP_INPUT,7,255,0) == -1 && accesses == before + 1);
    } else {
        assert(!result);
        for (unsigned i=STOP_SCHEDULE; i<=SPY; ++i)
            assert(!bridge_stop(i,i,255,0));
        assert(calls == 1 && !air.connected && !state.stage && accesses == before + 1);
    }
    return ack;
}

int main(void) {
    for (unsigned i=0; i<LENGTH-8; ++i) fixture[i] = i % 251;
    memcpy(fixture+LENGTH-8, "APP1\xc9\x89\x01\x01", 8);
    open_link(0);
    fail_reg = 0x2801c;
    assert(bridge_step(NULL,&reply) == -1 && state.aborted && !calls);
    open_link(0);
    now = anchor + 60000;
    assert(bridge_step(NULL,&reply) == -1 && state.aborted && !calls);
    transfer(0);
    unsigned before = accesses;
    assert(bridge_stop(STOP_INPUT,7,255,0) == -1 && state.aborted && !calls);
    assert(accesses == before + 1);
    rejected_restart();
    open_link(0);
    rejected_restart();
    termination();
    unsigned ack = shutdown_at(0,99999,0);
    shutdown_at(0,100000,0);
    shutdown_at(0,0,1);
    // Shift the whole trace so the clock wraps 50 ms after the ACK.
    unsigned start = 0u - ack - 50000;
    assert(shutdown_at(start,1,0) == 0u - 50000);
    shutdown_at(start,99999,0);
    shutdown_at(start,100000,0);
    shutdown_at(start,100001,0);
    puts("PASS virtual central, 90112 bytes, retries, terminal faults and spy");
}
