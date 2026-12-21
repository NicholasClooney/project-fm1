/* Upkr unpacker, two parity contexts (upkr -p 2), same stream rules as m-bootloader rust/src/upkr.rs,
 * after upkr's c_unpacker (public domain, Dennis Ranke). No bounds checks: the whole file is pinned
 * by MB's SHA-256 and CRC-16 before it runs, so a bad stream cannot get here. Returns the bytes written. */
typedef unsigned char u8;
typedef unsigned int u32;

static u8 probs[641];
static const u8 *in;
static u32 state;

static u32 bit(u32 c) {
    u32 p, lo, hi;
    while (state < 4096) state = state << 8 | *in++;
    p = probs[c];
    lo = state & 255;
    hi = state >> 8;
    if (lo < p) {
        state = p * hi + lo;
        probs[c] = p + ((256 - p + 8) >> 4);
        return 1;
    }
    state = (256 - p) * hi + lo - p;
    probs[c] = p - ((p + 8) >> 4);
    return 0;
}

static u32 number(u32 c) {
    u32 n = 0, at = 0;
    while (bit(c)) {
        n |= bit(c + 1) << at;
        at++;
        c += 2;
    }
    return n | 1u << at;
}

u32 upkr_unpack(u8 *out, const u8 *src) {
    u32 at = 0, off = 0, after = 0, i;
    in = src;
    state = 0;
    for (i = 0; i < 641; i++) probs[i] = 128;
    for (;;) {
        u32 base = (at & 1) << 8;
        if (bit(base)) {
            u32 n;
            if (after || bit(512)) {
                n = number(513);
                if (n == 1) return at;
                off = n - 1;
            }
            n = number(577);
            while (n--) {
                out[at] = out[at - off];
                at++;
            }
            after = 1;
        } else {
            u32 c = 1;
            while (c < 256) c = c << 1 | bit(base + c);
            out[at++] = (u8)c;
            after = 0;
        }
    }
}
