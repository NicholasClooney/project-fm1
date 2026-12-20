// Sizing harness only. All event data and confirmations are synthetic.
#include "../protocol/link.h"
#include "../protocol/runtime.h"

typedef uint8_t BYTE;
typedef uint32_t WORD;
typedef struct {
    BYTE data[64];
    WORD datalen;
    uint64_t bitlen;
    WORD state[8];
} SHA256_CTX;
#include "sha256.inc"

enum { LENGTH = 88*1024 };
_Static_assert(LENGTH <= MAX_IMAGE && 0x30000 + LENGTH <= 0x50000, "payload span");
#if !__STDC_HOSTED__
__attribute__((section(".payload")))
#endif
static uint8_t image[LENGTH];
extern Link state;
bool step(unsigned, uint64_t, uint8_t *, uint32_t, uint16_t, uint16_t, uint64_t, unsigned);

enum Op {
    BEGIN, SCAN, CONNECT, TICK, RX, TX_DONE, ABORT,
    STOP_INPUT, STOP_SCHEDULE, MASK, HANDLERS_IDLE, DMA_IDLE, RF_OFF,
    CLEAR_PENDING, RESTORE, RELEASE_TIMER, WATCHDOG_OFF, LSB60, VALIDATE, SYNC, SPY
};
typedef struct {
    unsigned op, epoch;
    uint64_t now, map;
    uint8_t *packet;
    uint32_t length;
    uint16_t interval, timeout;
    unsigned hop;
    bool confirmed, fault;
} Event;
#if !__STDC_HOSTED__
_Static_assert(sizeof(Event) == 44, "event scratch");
#endif

static unsigned epoch, phase, elapsed, budget;
volatile unsigned calls, entry, lsb;

static bool valid(void) {
    static const uint8_t pin[] = {
        0xf6,0x66,0xd4,0x46,0xe9,0x92,0x56,0x74,0x0a,0x2d,0x0c,0xc2,0x17,0x7e,0x70,0x8e,
        0x45,0xd5,0xc2,0x9b,0xe7,0x97,0xaf,0x2f,0xbe,0xa3,0x99,0x2c,0x13,0xd4,0x1a,0xeb
    };
    const uint8_t *tail = image + LENGTH - 8;
    if (memcmp(tail, "APP1", 4) || tail[6] != 1 || tail[7] != 1) return false;
    uint16_t crc = 0;
    for (unsigned i = 0; i < LENGTH-8; ++i) {
        crc ^= image[i] << 8;
        for (unsigned j = 0; j < 8; ++j)
            crc = (crc << 1) ^ (crc & 0x8000 ? 0x1021 : 0);
    }
    if (crc != (tail[4] | tail[5] << 8)) return false;
    SHA256_CTX ctx;
    BYTE digest[32];
    sha256_init(&ctx);
    sha256_update(&ctx, image, LENGTH);
    sha256_final(&ctx, digest);
    return !memcmp(digest, pin, sizeof pin);
}

static bool close_session(bool success) {
    disconnect_link(&state);
    phase = SPY+1; // terminal even on simulated return
    return success;
}

bool run(const Event *e) {
    if (e->fault || !e->epoch || phase > SPY) return close_session(false);
    if (!phase) {
        if (e->op != BEGIN || e->length != LENGTH) return close_session(false);
        epoch = e->epoch;
        budget = 4 * LENGTH; // finite protocol event budget including retries
        phase = STOP_INPUT;
        return step(BEGIN,0,image,LENGTH,0,0,0,0);
    }
    if (e->epoch != epoch) return close_session(false);
    if (phase == STOP_INPUT && e->op >= SCAN && e->op <= TX_DONE) {
        if (!budget--) return close_session(false);
        bool ok = step(e->op,e->now,e->packet,e->length,e->interval,e->timeout,e->map,e->hop);
        if (state.aborted) return close_session(false);
        return ok;
    }
    // Require peer ACK of last Write Response (empty LL reply may remain).
    if (e->op != phase || !e->confirmed || e->now < elapsed || e->now >= 500 ||
        !state.connected || state.busy || state.used || state.offset != LENGTH ||
        (state.pending && state.tx_len != 2)) return close_session(false);
    elapsed = e->now;
    if ((phase == VALIDATE || phase == SPY) && !valid()) return close_session(false);
    if (phase++ == SPY) {
        entry = 0x01c30000;
        lsb = 60;
        ++calls;
        return close_session(true);
    }
    return true;
}
