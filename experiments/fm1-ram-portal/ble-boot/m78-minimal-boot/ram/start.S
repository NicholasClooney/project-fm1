/* RAM test entry for m-flasher run-ram at 0x01C30000. The ROM calls the first byte like the
 * flash loader (same way the kit's apps start, see rust-poc/backup/kit/start.S). No return:
 * ram_main parks. Interrupts stay off. */
.section .entry,"ax",@progbits
.global start
start:
 cli
 r1 = zero_begin
 r2 = zero_end
 r3 = 0
2:
 if (r1 == r2) goto 3f
 [r1++] = r3
 goto 2b
3:
 r2 = exception_stack_top
 ssp = r2
 r2 = main_stack_top
 sp = r2
 call ram_main
1:
 goto 1b
