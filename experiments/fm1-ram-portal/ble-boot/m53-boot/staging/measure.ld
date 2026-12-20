SECTIONS {
  .text base : { *(.text*) }
  .rodata : { *(.rodata*) }
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) }
  ASSERT(. <= 0x1c09400, "outside private RAM")
  .payload 0x1c30000 (NOLOAD) : { *(.payload) }
}
