typedef unsigned char u8;
typedef unsigned int u32;
static u32 half(const u8 *p) { return p[0] | (p[1] << 8); }

// Disjoint caller-owned spans. No branch to decoded bytes.
int unpack(const u8 *src, u32 n, u8 *dst, u32 size) {
    if (n < 6 || !size || half(src) != n || half(src+2) != size) return 0;
    u32 pos = 6, out = 0;
    while (pos < n) {
        u32 token = src[pos++], count = (token & 127) + 1, back = 0;
        if (token >= 128) {
            if (pos == n) return 0;
            back = src[pos++] + 1;
            if (back > out) return 0;
        } else if (count > n - pos) return 0;
        if (count > size - out) return 0;
        while (count--) {
            dst[out] = back ? dst[out-back] : src[pos++];
            out++;
        }
    }
    if (out != size) return 0;
    u32 crc = 0;
    for (u32 i = 0; i < size; ++i) {
        crc ^= dst[i] << 8;
        for (int j = 0; j < 8; ++j)
            crc = (crc << 1) ^ (crc & 0x8000 ? 0x1021 : 0);
    }
    return (crc & 65535) == half(src+4);
}
