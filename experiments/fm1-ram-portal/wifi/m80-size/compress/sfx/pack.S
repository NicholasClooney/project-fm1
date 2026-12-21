/* The pack, last in the high part (sfx.ld), then the 8-byte APP1 trailer is added by build.py. */
.section .pack,"a",@progbits
.global __sfx_pack
__sfx_pack:
    .incbin "app.pack"
