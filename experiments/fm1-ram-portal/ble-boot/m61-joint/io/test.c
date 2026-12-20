#include "io.h"
#include <assert.h>
#include <stdio.h>

typedef struct {
    unsigned calls, fail, before, after, ctl, key, data;
} Mock;

static int access_word(void *ctx, unsigned write, unsigned reg, unsigned *word) {
    Mock *m = ctx;
    unsigned n = m->calls++;
    if (n == m->fail) return 0;
    unsigned start = 2*m->before;
    if (n < start || n >= start+23) {
        unsigned i = n < start ? n : n-start-23;
        unsigned busy = n < start ? m->before : m->after;
        if (i % 2) assert(write && reg == 0x14034 && !*word);
        else {
            assert(!write && reg == 0x14028);
            *word = i/2 < busy ? 1u << (20 + i/2%3) : 0x800000;
        }
    } else if (n == start+1) {
        assert(write && reg == 0x1402c && *word == m->data);
    } else {
        assert(reg == 0x14028);
        if (n == start) {
            assert(!write);
            *word = 0;
        } else if (n == start+2) {
            assert(write && *word == 65536+m->key);
            m->ctl = *word;
        } else if (n%2) {
            assert(!write);
            *word = m->ctl ^= 0x80000000u;
        } else {
            m->ctl = (m->ctl & ~16u) + (n < start+14 ? 16 : 0);
            assert(write && *word == m->ctl);
        }
    }
    return 1;
}

static void trial(unsigned key, unsigned before, unsigned after, unsigned fail, unsigned count, int ok) {
    Mock m = {0, fail, before, after, 0, key, ~key};
    M61IO io = {access_word, &m, 0};
    assert(m61_spi(&io, key, ~key) == ok);
    if (!ok) assert(!m61_spi(&io, 14, 0));
    assert(m.calls == count);
}

static void dma(void) {
    unsigned offsets[] = {408,692,976,1252};
    for (unsigned i = 0; i < 4; i++) {
        unsigned rx = i < 2, addr = 0x8e1c + offsets[i], len = rx ? 264 : 256;
        M61DMA d = {0x8e1c,0x8e1c,i,0,0};
        assert(m61_dma(&d,M61_SUBMIT,0,0,0));
        M61DMA bad = d;
        assert(!m61_dma(&bad,M61_BEAT,addr ^ 0x10000,len,rx));
        assert(!m61_dma(&bad,M61_BEAT,addr,len,rx));
        bad = d;
        assert(!m61_dma(&bad,M61_BEAT,addr,len,!rx));
        bad = d;
        assert(!m61_dma(&bad,M61_BEAT,addr,~0u,rx));
        assert(m61_dma(&d,M61_BEAT,addr,4,rx));
        bad = d;
        assert(!m61_dma(&bad,M61_COMPLETE,0,0,0));
        assert(m61_dma(&d,M61_BEAT,addr+4,len-4,rx));
        for (unsigned a = M61_COMPLETE; a <= M61_IDLE; a++) {
            assert(m61_dma(&d,a,0,0,0));
            bad = d;
            assert(!m61_dma(&bad,M61_BEAT,addr,4,rx));
        }
    }
    unsigned invalid[] = {0x3060,0x4001,0x8e20,0xa800,0x7fd80,~3u};
    for (unsigned i = 0; i < sizeof invalid / sizeof *invalid; ++i) {
        M61DMA d = {invalid[i],0x4000,0,0,0};
        assert(!m61_dma(&d,M61_SUBMIT,0,0,0));
    }
}

int main(void) {
    for (unsigned i = 0; i < 256; ++i)
        for (unsigned cmd = 14; cmd >= 13; --cmd)
            trial(i*256+cmd,0,0,~0u,24,1);
    for (unsigned i = 0; i < 28; ++i) trial(14,1,1,i,i+1,0);
    trial(14,999,999,~0u,4020,1);
    trial(14,1000,0,~0u,2000,0);
    trial(14,0,1000,~0u,2023,0);
    trial(6,0,0,~0u,0,0);
    trial(65550,0,0,~0u,0,0);

    M61Costs us = {1250,80,2,4,3,49,5,7,6,3};
    assert(m61_poll(&us));
    us.gap++;
    assert(!m61_poll(&us));
    us.reuse = 2000;
    us.gap = 1219;
    assert(m61_poll(&us));
    us.gap++;
    assert(!m61_poll(&us));
    us.gap = ~0u;
    assert(!m61_poll(&us));
    us.gap = us.reuse = 0;
    assert(!m61_poll(&us));
    dma();
    puts("512 SPI keys, fault sweep, polling and DMA passed");
}
