/* SFX layout: stage A at 0x01C30000 (the file's first bytes, as MB calls it), then the unpacker and the pack,
 * stored right behind A but linked high at SFX_HI, where stage A copies them. SFX_HI is inside the app's own
 * .bss/stack area, which nothing touches before app_start clears it. */
ENTRY(sfx_entry)
SFX_HI = 0x01C60000;
SECTIONS {
    .entry 0x01C30000 : { KEEP(*(.entry)) }
    __sfx_lma = ALIGN(4);
    .sfx SFX_HI : AT(__sfx_lma) {
        __sfx_vma = .;
        *(.text .text.*) *(.rodata .rodata.*) *(.data .data.*)
        . = ALIGN(4);
        __sfx_pack = .;
        KEEP(*(.pack))
        __sfx_end = .;
    }
    .bss (NOLOAD) : { *(.bss .bss.*) *(COMMON) }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.llvm_addrsig) }
}
