// Synthetic PI32v2 cost probe. All observations are injected.
typedef unsigned char byte;
typedef unsigned int word;
enum { LOCK, G2, G3, G4, BURST, LIVE, EDGE, PULSE, SAMPLE, BANK, TRIM,
       PATCH, NEXT, READBACK, LUT, COMP, READY, FAILED };
enum { LOW, HIGH, HIT };
enum { RX = 256, EVENT = 1 };
static const byte minimum[] = {
    [G2]=28, [G3]=62, [EDGE]=2, [PULSE]=2, [SAMPLE]=50, [PATCH]=37, [NEXT]=30
};
static struct {
    word tick;
    byte phase, lo, hi, band, trim, rx, busy;
} s;
static _Alignas(4) byte pool[1508];

static int fail(void) {
    s.phase = FAILED;
    return -1;
}

// One synthetic observation per transition. SEARCH repeats on a miss.
static int calibration(word tick, word op, word value) {
    word dt = tick - s.tick;
    if (op != s.phase || dt >= 500 || (op < sizeof minimum && dt < minimum[op]))
        return fail();
    s.tick = tick;
    s.phase++;
    switch (op) {
    case LOCK:
        if (value != 1) return fail();
        s.hi = 63;
        s.band = 31;
        break;
    case BURST:
        if (value != 16) return fail();
        break;
    case LIVE:
        pool[0] = (value >> 14) & 1;
        break;
    case SAMPLE:
        if (value == HIT) break;
        if (value == LOW && s.band < s.hi) s.lo = s.band + 1;
        else if (value == HIGH && s.band > s.lo) s.hi = s.band - 1;
        else return fail();
        s.band = (s.lo + s.hi) >> 1;
        s.phase = EDGE;
        break;
    case BANK:
        if (value != s.band) return fail();
        break;
    case TRIM:
        if (value > 255) return fail();
        s.trim = value;
        break;
    case LUT:
        if (value != (word)(s.trim << 8 | s.band)) return fail();
        break;
    }
    return s.phase;
}

enum { SNAPSHOT = 100, RELEASE, SEND, STOP, MASK, IDLE, OFF, CLEAR, RESTORE, DONE };
static byte shutdown;
// Slot arithmetic from radio/bounds.py. No descriptor programming.
int step(word tick, word op, word value, byte *data, word length) {
    if (s.phase < READY) return calibration(tick, op, value);
    if (s.phase != READY || tick - s.tick >= 7500) return fail();
    s.tick = tick;
    if (shutdown || op == STOP) {
        if (op != (shutdown ? shutdown : STOP) || op > RESTORE || value != 1)
            return fail();
        if (op == IDLE) {
            s.rx = 0;
            s.busy = 0;
        }
        shutdown = op + 1;
        return shutdown;
    }
    if (op == RELEASE && s.rx) {
        s.rx = 0;
        return 0;
    }
    if (!data || !length) return fail();
    if (op == SEND && value < 2 && length <= 256 && !s.busy) {
        byte *dst = pool + (value ? 0x4e4 : 0x3d0);
        for (word i = 0; i < length; ++i) dst[i] = data[i];
        s.busy = value + 1;
        return 0;
    }
    // Two identical pending snapshots, completed RX slot and TX slot.
    if (op != SNAPSHOT || length > 264) return fail();
    word flags = value & 0x1ff;
    if (!flags || (flags & ~(RX | EVENT)) || (value >> 16) != flags ||
        (value & 0xf800)) return fail();
    if (flags & RX) {
        if (s.rx) return fail();
        s.rx = 1;
        byte *src = pool + (value & 512 ? 0x2b4 : 0x198);
        for (word i = 0; i < length; ++i) data[i] = src[i];
    }
    if (flags & EVENT) {
        if (s.busy != 1 + ((value >> 10) & 1)) return fail();
        s.busy = 0;
    }
    return flags;
}
