// Offline M61 full-lto fixture. Caller owns span bytes, ending at decoder.
typedef unsigned char Byte;
typedef unsigned U;
enum { BODY = 20128, STREAM = 17417, ARENA = 0x9200 - 0x20a0 };

static U half(const Byte *p) { return p[0] | (p[1] << 8); }

static U checksum(const Byte *ram, U out) {
    U crc = 0;
    for (U i = 0; i < out; ++i) {
        crc ^= ram[i] << 8;
        for (U j = 0; j < 8; ++j)
            crc = (crc << 1) ^ (crc & 32768 ? 0x1021 : 0);
    }
    return crc & 65535;
}

int expand(Byte *ram, U span, U n) {
    if (span > ARENA || span < BODY || n != STREAM || n > span) return 0;
    U pos = span - n, out = 0;
    if (half(ram + pos) != n || half(ram + pos + 2) != BODY ||
        half(ram + pos + 4) != 0xd03f) return 0;
    if (checksum(ram + pos, n) != 0x8fbc) return 0;
    pos += 6;
    while (pos < span) {
        U token = ram[pos++], count = (token & 127) + 1;
        if (count > BODY - out) return 0;
        if (token < 128) {
            if (count > span - pos) return 0;
            // Read first. Both cursors advance equally, so out <= pos persists.
            while (count--) {
                Byte b = ram[pos++];
                ram[out++] = b;
            }
        } else {
            if (pos == span) return 0;
            U distance = ram[pos++] + 1;
            if (distance > out || count > pos - out) return 0;
            while (count--) {
                ram[out] = ram[out - distance];
                ++out;
            }
        }
    }
    if (out != BODY) return 0;
    return checksum(ram, BODY) == 0xd03f;
}

#ifndef HOST
extern Byte arena[];
volatile U decoded;
void boot(void) { decoded = expand(arena, ARENA, STREAM); }
#endif
