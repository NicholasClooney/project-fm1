/* Stage B's frame: keep r0 and r1 (and the return address) across the unpack, then leave this code for
 * the app with nothing of ours on the stack. A plain tail call is not possible: the backend has no indirect
 * tail call, and a call would return into this code, which the app's own .bss has overwritten by then. */
.section .text.sfx_main,"ax",@progbits
.global sfx_main
.type sfx_main,@function
sfx_main:
    [--sp] = {rets, r5-r4}
    r4 = r0
    r5 = r1
    call sfx_unpack
    r0 = r4
    r1 = r5
    {rets, r5-r4} = [sp++]
    r2 = 0x01C30000
    goto r2
.size sfx_main,.-sfx_main
