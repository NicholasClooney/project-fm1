ENTRY(start)
SECTIONS {
 .entry 0x1c02000 : { *(.entry) }
 .identity 0x1c02040 : { KEEP(*(.identity)) }
 .normal 0x1c02070 : { *(.normal) }
 .text : { *(.text*) }
 .rodata : { *(.rodata*) }
 .data : { *(.data*) . = ALIGN(4); }
 load_end = .;
 .bss (NOLOAD) : {
   zero_begin = .;
   *(.bss*) *(COMMON)
   . = ALIGN(4);
   zero_end = .;
 }
 system_top = 0x1c09800;
 main_top = 0x1c0a800;
 ASSERT(start == 0x1c02000 && SIZEOF(.entry) <= 64, "entry")
 ASSERT(SIZEOF(.identity) == 48 && normal == 0x1c02070, "identity")
 ASSERT(zero_end > zero_begin && zero_end <= 0x1c09400 && (zero_begin % 4) == 0, "RAM")
 .payload 0x1c30000 (NOLOAD) : { *(.payload) }
}
