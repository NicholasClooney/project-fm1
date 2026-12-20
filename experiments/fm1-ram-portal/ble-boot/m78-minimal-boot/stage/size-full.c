
#include <stdbool.h>
#include <stdint.h>
#include "../../m53-boot/protocol/link.h"
#include "../../m53-boot/protocol/runtime.h"
#include "../../m68-peripheral/ll/ll.h"
#include "../../m68-peripheral/radio/radio.h"
#include "../../m73-fused/link.h"
typedef uint8_t BYTE; typedef uint32_t WORD;
typedef struct { BYTE data[64]; WORD datalen; uint64_t bitlen; WORD state[8]; } SHA256_CTX;
#include "../../m53-boot/staging/sha256.inc"
// The size check keeps the M73 PLAY image length and pin so the bytes match the M78 size map.
#ifndef PAYLOAD_LENGTH
#define PAYLOAD_LENGTH (88*1024)
#endif
#ifndef PAYLOAD_PIN
#define PAYLOAD_PIN 0xf6,0x66,0xd4,0x46,0xe9,0x92,0x56,0x74,0x0a,0x2d,0x0c,0xc2,0x17,0x7e,0x70,0x8e, \
        0x45,0xd5,0xc2,0x9b,0xe7,0x97,0xaf,0x2f,0xbe,0xa3,0x99,0x2c,0x13,0xd4,0x1a,0xeb
#endif
enum { LENGTH = PAYLOAD_LENGTH };
__attribute__((section(".payload"))) static uint8_t image[LENGTH];
extern Link state;
int m61_rf(unsigned start, const unsigned char *const rec[]);
volatile unsigned calls, entry, lsb;
static struct { volatile unsigned command; volatile int result; unsigned char a[2], b[7], c[20]; } mock;
static ll_state air;
static M61IO trace;
static bool bridging;
static unsigned budget;

static bool valid(void) {
    static const uint8_t pin[] = { PAYLOAD_PIN };
    SHA256_CTX ctx; BYTE digest[32];
    sha256_init(&ctx); sha256_update(&ctx, image, LENGTH); sha256_final(&ctx, digest);
    return !memcmp(digest, pin, sizeof pin);
}
static int fail(void) {
    bridging = false;
    ll_disconnect(&air, 0);
    disconnect_link(&state);
    return -1;
}
int bridge_start(M61IO io, unsigned key, unsigned value) {
    unsigned now;
    if (bridging) return fail();
    trace = io;
    if (!m68_radio_upload(&trace, key, value) || !m68_radio_time(&trace, &now) ||
        !advertise(&state, image, LENGTH) ||
        !ll_init(&air, now, state.tx+2, state.tx+8, state.tx_len-8)) return fail();
    bridging = true; tx_done(&state); budget = 4*LENGTH;
    return 0;
}
int bridge_step(const ll_packet *in, ll_packet *out) {
    unsigned now;
    if (!bridging || !m68_radio_time(&trace, &now)) return fail();
    unsigned waiting = air.tx_len;
    int tx = ll_step(&air, now, in, out);
    if (!m68_radio_channel(&trace, tx ? out->channel : air.channel)) return fail();
    if (!air.connected) return state.connected ? (fail(), -1) : tx;
    if (!air.tx_len && (waiting || air.rx_len)) {
        if (budget < 3) return fail();
        budget -= 3;
        unsigned n = ll_recv(&air, state.rx);
        if (n && n < 5) return fail();
        if (n) air.tx_len = m73_dispatch(&state, n, air.tx);
        if (state.offset == LENGTH && valid()) { entry = 0x01c30000; lsb = 60; ++calls; bridging = false; }
    }
    return tx;
}
static volatile struct { unsigned op; M61IO io; unsigned a, b; const ll_packet *in; ll_packet *out; } request;
void play_entry(void) {
    const unsigned char *records[] = {mock.a, mock.b, mock.c};
    unsigned cmd = mock.command;
    switch (request.op) {
    case 1: mock.result = bridge_start(request.io, request.a, request.b); break;
    case 2: mock.result = bridge_step(request.in, request.out); break;
    default: mock.result = m61_rf(cmd, cmd ? records : 0);
    }
}
