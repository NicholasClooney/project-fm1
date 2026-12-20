// M78 RAM test, stage 1: run the minimal stage's protocol and trust code on the real chip without a radio.
// An in-image "virtual central" feeds the stub payload to the stage's own ATT code (m73_dispatch) in the
// same 16 byte chunks the host sender writes, then SHA-256 is compared with the pin. Result goes on the screen.
// The radio is NOT here: see the README. Nothing in this image touches flash (see audit.py).
#include <stdbool.h>
#include <stdint.h>
#include "io.h"
#include "screen.h"
#include "../../m53-boot/protocol/link.h"
#ifdef HOST
#include <string.h>
#else
#include "../../m53-boot/protocol/runtime.h"
#endif
#include "../../m73-fused/link.h"
typedef uint8_t BYTE; typedef uint32_t WORD;
typedef struct { BYTE data[64]; WORD datalen; uint64_t bitlen; WORD state[8]; } SHA256_CTX;
#include "../../m53-boot/staging/sha256.inc"

enum { LENGTH = PAYLOAD_LENGTH, CHUNK = 16 };
static uint8_t image[LENGTH];
extern Link state;
static const uint8_t pin[] = { PAYLOAD_PIN };

// Same generator as host/send.py stub_payload().
static uint8_t stub_byte(unsigned i) { return (uint8_t)(i * 7 + 3 + (i >> 8)); }

static bool sha_ok(void) {
    SHA256_CTX ctx; BYTE digest[32];
    sha256_init(&ctx); sha256_update(&ctx, image, LENGTH); sha256_final(&ctx, digest);
    return !memcmp(digest, pin, sizeof pin);
}

// L2CAP frame (len, cid 4) around one ATT PDU; returns the response ATT length via out.
static unsigned att(const uint8_t *pdu, unsigned n, uint8_t out[27]) {
    memcpy(state.rx, (uint8_t[]){n, 0, 4, 0}, 4);
    memcpy(state.rx + 4, pdu, n);
    return m73_dispatch(&state, n + 4, out);
}

static bool deliver(void) {
    uint8_t out[27], pdu[23];
    for (unsigned at = 0; at < LENGTH; at += CHUNK) {
        pdu[0] = 0x12; pdu[1] = 3; pdu[2] = 0;
        memcpy(pdu + 3, (uint8_t[]){at, at >> 8, at >> 16, at >> 24}, 4);
        for (unsigned i = 0; i < CHUNK; i++) pdu[7 + i] = stub_byte(at + i);
        unsigned r = att(pdu, 7 + CHUNK, out);
        if (r != 5 || out[4] != 0x13) return false;  // 4 byte L2CAP header + 1 byte write response
    }
    return state.offset == LENGTH;
}

#ifdef M78_DISCOVERY
// What CoreBluetooth asks first: MTU, primary services, characteristics.
static bool discovery(void) {
    uint8_t out[27];
    static const uint8_t mtu[] = {2, 23, 0};
    static const uint8_t grp[] = {0x10, 1, 0, 0xff, 0xff, 0, 0x28};
    static const uint8_t chr[] = {0x08, 1, 0, 0xff, 0xff, 3, 0x28};
    static const uint8_t more[] = {0x10, 4, 0, 0xff, 0xff, 0, 0x28};
    return att(mtu, 3, out) == 7 && out[4] == 3 && out[5] == 23 &&
           att(grp, 7, out) == 12 && out[4] == 0x11 && out[8] == 3 && out[10] == 0xf0 && out[11] == 0xff &&
           att(chr, 7, out) == 13 && out[4] == 9 && out[8] == 8 && out[9] == 3 && out[11] == 0xf1 &&
           att(more, 7, out) == 9 && out[4] == 1 && out[8] == 0x0a;
}
#endif

static void band(unsigned i, unsigned color) { screen_rect(0, i * 48, 240, 46, color); }

// P33 register 0x80 and 0xef, as hal_early in m-bootloader: clears the watchdog enable bit.
static void watchdog_off(void) {
    const u32 P = 0x13e08;
    for (int step = 0; step < 3; step++) {
        if (step == 0) put(P, get(P) | 1);
        field(P, 0, 12);
        put(P + 4, step == 0 ? 64 : step == 1 ? 128 : 239);
        field(P, 0, 16);
        for (int n = 256; (get(P) & 2) && --n;) {}
    }
    field(P, 1, 0);
}

void ram_main(void) {
    watchdog_off();
    screen_init();
    band(0, GREEN);  // 0 alive: the ROM ran the image and the screen works
    bool ok = advertise(&state, image, LENGTH);
#ifdef M78_DISCOVERY
    band(1, ok && discovery() ? GREEN : RED);  // 1 discovery answers
#else
    band(1, GRAY);
#endif
    ok = ok && deliver();
    band(2, ok ? GREEN : RED);  // 2 every chunk accepted through dispatch
    band(3, ok && sha_ok() ? GREEN : RED);  // 3 SHA-256 equals the pin
    image[LENGTH / 2] ^= 1;
    band(4, sha_ok() ? RED : GREEN);  // 4 a flipped bit is rejected (green = correctly rejected)
#ifdef HOST
    return;
#else
    for (;;) {}
#endif
}
