// Exercise the sizing entry itself with two different caller-owned ranges.
#include <assert.h>
#include "probe.c"

#define STEP(op, bytes, n) step(op, 10, bytes, n, 8, 80, 5, 5)

int main(void) {
    static uint8_t large[MAX_IMAGE];
    uint8_t small[16] = {0};
    uint8_t packet[] = {2, 12, 8, 0, 4, 0, 18, 3, 0, 0, 0, 0, 0, 42};
    assert(STEP(0,large,sizeof large));
    assert(STEP(5,NULL,0) && STEP(1,NULL,0));
    assert(STEP(5,NULL,0) && STEP(2,NULL,0));
    assert(STEP(3,NULL,0) && STEP(4,packet,sizeof packet));
    assert(state.offset == 1 && large[0] == 42 && state.tx[6] == 19);
    assert(STEP(5,NULL,0) && !STEP(6,NULL,0));
    assert(!state.stage && !state.offset);
    assert(STEP(0,small,sizeof small));
    assert(STEP(5,NULL,0) && STEP(2,NULL,0) && STEP(3,NULL,0));
    packet[9] = 1; // 65536 cannot alias zero after shrinking.
    assert(STEP(4,packet,sizeof packet));
    assert(state.tx[6] == 1 && !state.offset && !small[0] && large[0] == 42);
}
