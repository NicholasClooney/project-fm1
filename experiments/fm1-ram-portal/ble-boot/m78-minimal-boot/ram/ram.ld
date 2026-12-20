/* M78 RAM test: flat image for `m-flasher run-ram --addr 0x01C30000`. First byte is the entry. */
ENTRY(start)
SECTIONS {
 .text 0x1c30000 : {
   KEEP(*(.entry))
   *(.text*) *(.rodata*) *(.data*)
   . = ALIGN(4);
 }
 image_end = .;
 .bss (NOLOAD) : {
   zero_begin = .;
   *(.bss*) *(COMMON)
   . = ALIGN(4);
   zero_end = .;
 }
 .stacks (NOLOAD) : {
   . = ALIGN(8);
   . += 1024; exception_stack_top = .;
   . += 4096; main_stack_top = .;
 }
 ASSERT(start == 0x1c30000, "entry must be the first byte")
 ASSERT(main_stack_top <= 0x1c7fd80, "image, bss and stacks must end by 0x01C7FD80")
 /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.llvm_addrsig) }
}
