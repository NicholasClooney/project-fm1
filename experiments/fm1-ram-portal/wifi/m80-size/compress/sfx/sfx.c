/* Self-extracting RAM app for the M79 flasher (M80). MB loads this file at 0x01C30000 and calls its first byte
 * as any RAM app (docs/SPEC.md 11.8). Stage A copies the unpacker and the pack up to SFX_HI, stage B unpacks the
 * original app image over 0x01C30000 and jumps to it with r0 and r1 as MB gave them. Neither stage keeps state
 * or a stack frame past the jump, so the app returns to MB's caller as it did before. The pack's own region is
 * the app's .bss, which app_start clears after the unpack. */
typedef unsigned char u8;
typedef unsigned int u32;
extern u32 upkr_unpack(u8 *out, const u8 *src);
extern void sfx_main(u32 a0, u32 a1);
extern u8 __sfx_lma[], __sfx_vma[], __sfx_end[], __sfx_pack[];

#define APP ((u8 *)0x01C30000)

/* Called by sfx_main (jump.S), which keeps r0, r1 and the return address, and jumps to the app after. */
void sfx_unpack(void) {
    upkr_unpack(APP, __sfx_pack);
}

__attribute__((section(".entry"), noinline)) void sfx_entry(u32 a0, u32 a1) {
    const u8 *from = __sfx_lma;
    u8 *to = __sfx_vma;
    while (to != __sfx_end) *to++ = *from++;
    sfx_main(a0, a1);
}
