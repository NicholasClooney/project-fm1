#include "radio.h"
#include <assert.h>
#include <stdio.h>

typedef struct {
    unsigned count, fail, channel, ticks, ctl;
} Trace;

static int access_word(void *ctx, unsigned write, unsigned reg, unsigned *word) {
    Trace *t = ctx;
    if (++t->count == t->fail) return -1;
    switch (reg) {
    case 0x10804:
        assert(!write);
        *word = t->ticks++;
        break;
    case 0x28020:
        assert(write && t->count == 1 && *word == 0x2000 + t->channel);
        break;
    case 0x2801c:
        assert(write && t->count == 2 && *word == 0x1805);
        break;
    case 0x14028:
        if (write) t->ctl = *word;
        else *word = t->ctl;
        break;
    case 0x1402c:
        assert(write && *word == 123);
        break;
    default: assert(0);
    }
    return 1;
}

int main(void) {
    Trace t = {.ticks = ~0u};
    M61IO io = {access_word, &t, 0};
    unsigned ticks;
    assert(m68_radio_time(&io, &ticks) && ticks == ~0u);
    assert(m68_radio_time(&io, &ticks) && ticks == 0);
    t.count = 0;
    assert(m68_radio_upload(&io, 0xff0e, 123));
    assert(t.count == 24 && t.ctl == 0x1ff0e);
    for (unsigned ch = 0; ch < 40; ++ch) {
        t = (Trace){.channel = ch};
        assert(m68_radio_channel(&io, ch) && t.count == 2);
    }
    for (unsigned fail = 0; fail <= 2; ++fail) {
        t = (Trace){.fail = fail};
        io.failed = 0;
        assert(!m68_radio_channel(&io, fail ? 0 : 40));
        assert(io.failed && !m68_radio_time(&io, &ticks) && t.count == fail);
    }
    t = (Trace){.fail = 1};
    io.failed = 0;
    ticks = 77;
    assert(!m68_radio_time(&io, &ticks) && ticks == 77 && io.failed);
    unsigned char byte = 42;
    unsigned len = 99;
    io.failed = 0;
    assert(!m68_radio_tx(&io, 37, 200, &byte, 1) && io.failed);
    io.failed = 0;
    assert(!m68_radio_rx(&io, 37, 200, &byte, 1, &len) && io.failed);
    assert(byte == 42 && len == 99 && t.count == 1);
    puts("M68 mock TIMER4 wrap, SPI, 40 fixed channels, failures and packet refusal passed");
}
