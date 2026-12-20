/* WL82 SPEC 4.1, 8.1. r0 remains live throughout. */
.section .entry,"ax",@progbits
.global start
start:
 r2 = 0
 rete = r2
 r1 = normal
 reti = r1
 rti
.section .identity,"a",@progbits
.ascii "AC79BLIDfm1"
.zero 5
.asciz "portal-m53-A"
.zero 19
.section .normal,"ax",@progbits
.global normal
normal:
 cli
 r1 = system_top
 ssp = r1
 r1 = main_top
 sp = r1
 r1 = zero_begin
 r2 = zero_end
 r3 = 0
2:
 [r1++] = r3
 if (r1 != r2) goto 2b
 call boot
1:
 goto 1b
