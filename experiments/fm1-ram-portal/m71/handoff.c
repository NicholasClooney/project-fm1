// Offline link only. Included after the specialized M67 expand function.
extern Byte arena[];
volatile U decoded;

void *boot(void *desc) {
    decoded = expand(arena, ARENA, STREAM);
    if (!decoded)
        for (;;) __asm__ volatile("nop");
    volatile Byte *p = arena + BODY;
    for (U i = 0; i < STATE_BYTES; ++i) p[i] = 0;
    return desc;
}
