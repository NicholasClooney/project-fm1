#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "path.c"
#include "unpack.c"

static byte frame[265];
static void start(word end) {
    memset(&s, 0, sizeof s);
    shutdown = 0;
    for (word i = 0; i < end; i++) {
        word value = i == LOCK ? 1 : i == BURST ? 16 : i == SAMPLE ? HIT :
                     i == BANK ? 31 : i == TRIM ? 7 : i == LUT ? 0x71f : 0;
        assert(step(s.tick+100, i, value, NULL, 0) == i+1);
    }
}

static void paths(void) {
    for (word i = 0; i < READY; ++i) {
        start(i);
        assert(step(s.tick+100, i+1, 0, NULL, 0) == -1);
        start(i);
        assert(step(s.tick+500, i, 0, NULL, 0) == -1);
        if (i < sizeof minimum && minimum[i]) {
            start(i);
            assert(step(s.tick+minimum[i]-1, i, HIT, NULL, 0) == -1);
        }
    }
    start(EDGE);
    for (int i = 0; i < 7; ++i) {
        assert(step(s.tick+2, EDGE, 0, NULL, 0) == PULSE);
        assert(step(s.tick+2, PULSE, 0, NULL, 0) == SAMPLE);
        assert(step(s.tick+50, SAMPLE, LOW, NULL, 0) == (i == 6 ? -1 : EDGE));
    }
    for (word slot = 0; slot < 2; ++slot) {
        start(READY);
        memset(frame, 3, sizeof frame);
        assert(!step(s.tick, SEND, slot, frame, 256));
        assert(pool[(slot ? 0x4e4 : 0x3d0)+255] == 3);
        pool[(slot ? 0x2b4 : 0x198)+263] = 42;
        word both = (RX|EVENT)*65537u + slot*1536;
        assert(step(s.tick, SNAPSHOT, both, frame, 264) == (RX|EVENT));
        assert(frame[263] == 42 && frame[264] == 3);
        assert(!step(s.tick, RELEASE, 0, NULL, 0));
        for (word i = STOP; i <= RESTORE; i++)
            assert(step(s.tick+1, i, 1, NULL, 0) == i+1);
        assert(step(s.tick, SEND, slot, frame, 1) == -1);
    }
    start(READY);
    assert(step(s.tick, SEND, 0, frame, 257) == -1);
    start(READY);
    assert(!step(s.tick, SEND, 0, frame, 1));
    assert(step(s.tick, SEND, 1, frame, 1) == -1);
    start(READY);
    assert(step(s.tick, SNAPSHOT, RX, frame, 1) == -1);
    start(READY);
    assert(step(s.tick, SNAPSHOT, RX*65537, frame, 1) == RX);
    assert(step(s.tick, SNAPSHOT, RX*65537, frame, 1) == -1);
}

int main(int argc, char **argv) {
    paths();
    assert(argc == 3);
    byte in[4096], ref[4096], out[4096];
    FILE *a = fopen(argv[1],"rb"), *b = fopen(argv[2],"rb");
    assert(a && b);
    word n = fread(in,1,sizeof in,a), size = fread(ref,1,sizeof ref,b);
    assert(n < sizeof in && size < sizeof ref);
    assert(unpack(in,n,out,size) && !memcmp(ref,out,size));
    assert(!unpack(in,n,out,size-1));
    for (word i = 0; i < n; ++i) assert(!unpack(in,i,out,size));
    in[4] ^= 1;
    assert(!unpack(in,n,out,size));
    in[4] ^= 1;
    in[6] = 128;
    assert(!unpack(in,n,out,size));
}
