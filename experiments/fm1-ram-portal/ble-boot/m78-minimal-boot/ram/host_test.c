// Host harness for ram/main.c: fake registers and screen, the stage's real ATT and SHA code.
//   host_test bands        run ram_main, print the five band colors
//   host_test feed         read hex chunk values on stdin, deliver each as an ATT write request
//                          through the stage, print each response, then print SHA ok/bad
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "main.c"
u32 get(u32 a) { (void)a; return 0; }
void put(u32 a, u32 v) { (void)a; (void)v; }
void fence(void) {}
static unsigned colors[5];
void screen_init(void) {}
void screen_rect(unsigned x, unsigned y, unsigned w, unsigned h, unsigned c) {
    (void)x; (void)w; (void)h;
    if (y % 48 == 0 && y < 240) colors[y / 48] = c;
}
int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "bands")) {
        ram_main();
        for (int i = 0; i < 5; i++) printf("%04x\n", colors[i]);
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "feed")) {
        if (!advertise(&state, image, LENGTH)) return 2;
        char line[128];
        while (fgets(line, sizeof line, stdin)) {
            uint8_t pdu[23], out[27];
            unsigned n = 3;
            pdu[0] = 0x12; pdu[1] = 3; pdu[2] = 0;
            for (char *p = line; p[0] && p[1] && p[0] != '\n'; p += 2, n++) {
                char b[3] = {p[0], p[1], 0};
                pdu[n] = (uint8_t)strtoul(b, 0, 16);
            }
            unsigned r = att(pdu, n, out);
            printf("%u", r);
            for (unsigned i = 0; i < r; i++) printf(" %02x", out[i]);
            printf("\n");
        }
        printf("offset %u sha %s\n", (unsigned)state.offset, sha_ok() ? "ok" : "bad");
        return 0;
    }
    return 2;
}
