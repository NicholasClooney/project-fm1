SECTIONS {
  .text base : { *(.text*) }
  .rodata : { *(.rodata*) }
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) }
  ASSERT(. <= 0x1c09400, "outside private RAM")
}
