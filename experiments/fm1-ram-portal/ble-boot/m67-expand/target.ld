ENTRY(start)
SECTIONS {
 .entry 0x1c02000 : { *(.entry) }
 .identity 0x1c02040 : { KEEP(*(.identity)) }
 .normal 0x1c02070 : { *(.normal) }
 arena = .;
 ASSERT(arena == 0x1c020a0 && SIZEOF(.identity) == 48, "startup")
 .text 0x1c09200 : { *(.text*) *(.rodata*) *(.data*) . = ALIGN(4); }
 .bss (NOLOAD) : {
   zero_begin = .;
   *(.bss*) *(COMMON)
   zero_end = .;
 }
 ASSERT(zero_end - zero_begin == 4 && zero_end <= 0x1c09400, "decoder")
 system_top = 0x1c09800;
 main_top = 0x1c0a800;
}
