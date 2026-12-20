ENTRY(step)
SECTIONS {
 .text 0x1c02000 : { *(.text*) }
 .rodata : { *(.rodata*) }
 .data : { *(.data*) }
 .bss (NOLOAD) : { *(.bss*) }
}
