#include <assert.h>
#include <stdio.h>
#include IMPLEMENTATION

_Static_assert(LENGTH == 90112, "virtual transfer size");
static int mailbox;

static int record(int result) {
    printf("%d %u %u %u %u %u\n", result, state.offset, state.aborted,
           calls, entry, lsb);
    return result;
}

static int checked_start(M61IO io, unsigned key, unsigned value) {
    if (!mailbox) return record(bridge_start(io,key,value));
    request.op = 1;
    request.io = io;
    request.a = key;
    request.b = value;
    play_entry();
    return record(mock.result);
}

static int checked_step(const ll_packet *in, ll_packet *out) {
    int result;
    if (mailbox) {
        request.op = 2;
        request.in = in;
        request.out = out;
        play_entry();
        result = mock.result;
    } else result = bridge_step(in,out);
    if (result > 0) {
        assert(out->len <= sizeof out->pdu);
        printf("%u %u %u %u %u ",out->at,out->aa,out->crc,out->channel,out->len);
        for (unsigned i=0; i<out->len; ++i) printf("%02x",out->pdu[i]);
        putchar('\n');
    }
    return record(result);
}

static int checked_stop(unsigned op, unsigned tick, unsigned evidence, unsigned hazards) {
    if (!mailbox) return record(bridge_stop(op,tick,evidence,hazards));
    request.op = 3;
    request.a = op;
    request.b = tick;
    request.c = evidence;
    request.d = hazards;
    play_entry();
    return record(mock.result);
}

#define bridge_start checked_start
#define bridge_step checked_step
#define bridge_stop checked_stop
#include "central.h"

// M68 accepts complete frames only. Drive fragmentation via legacy PLAY.
static int legacy(unsigned op, unsigned tick, uint8_t *data, unsigned length) {
    request.op = 0;
    mock.command = 2;
    mock.event = (Event){.op=op,.epoch=9,.now=tick,.packet=data,.length=length,
                         .interval=8,.timeout=80,.map=5,.hop=5};
    play_entry();
    assert(state.tx_len <= sizeof state.tx);
    for (unsigned i=0; i<state.tx_len; ++i) printf("%02x",state.tx[i]);
    putchar('\n');
    return record(mock.result);
}

static void fragments(int malformed) {
    phase = epoch = elapsed = calls = 0;
    assert(legacy(BEGIN,0,NULL,LENGTH));
    assert(legacy(TX_DONE,0,NULL,0));
    assert(legacy(CONNECT,10,NULL,0));
    uint8_t first[] = {2,5,3,0,4,0,2};
    uint8_t last[] = {13,2,23,0};
    assert(legacy(TICK,10,NULL,0));
    assert(legacy(RX,10,first,sizeof first));
    assert(state.used == 5 && state.tx_len == 2);
    assert(legacy(TX_DONE,10,NULL,0));
    assert(legacy(TICK,18,NULL,0));
    if (malformed) {
        last[0] = 14; // second start before continuation
        assert(!legacy(RX,18,last,sizeof last));
        assert(state.aborted && !state.stage && !calls);
    } else {
        assert(legacy(RX,18,last,sizeof last));
        assert(!state.used && state.tx_len == 9 && state.tx[6] == 3);
    }
}

int main(void) {
    fragments(0);
    fragments(1);
    for (mailbox=0; mailbox<=1; ++mailbox) {
        central();
        for (unsigned fault=0; fault<3; ++fault) {
            transfer(0);
            exchange(NULL,0,0);
            if (fault == 2) image[0] ^= 1;
            unsigned stop = fault == 2 ? VALIDATE : RESTORE;
            for (unsigned i=STOP_INPUT; i<stop; ++i)
                assert(!bridge_stop(i,i,255,0));
            assert(bridge_stop(stop,stop,fault ? 255 : 0,fault == 1) == -1);
            assert(bridge_stop(stop,stop,255,0) == -1 && !calls && !state.stage);
        }
        phase = epoch = elapsed = calls = 0;
        fail_reg = 0x1402c;
        assert(bridge_start((M61IO){access_mock,&now,0},14,42) == -1);
        assert(!calls && !state.stage);
    }
}
