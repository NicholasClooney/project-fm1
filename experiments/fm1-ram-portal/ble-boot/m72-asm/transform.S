/* PI32v2 r3 leaf. r0 = ctx, r1 = block (possibly ctx->data).
 * Consume all 64 bytes before writing state. 48 saved + 256 local. */
.section .text.sha256_transform,"ax",@progbits
.global sha256_transform
.type sha256_transform,@function
sha256_transform:
 [--sp] = {r15-r4}
 sp += -256
 r0 = r0 + 76
 r3 = sp + 0
 r2 = 16
1:
 r4 = b[r1+0] (u)
 r4 = r4 << 8
 r5 = b[r1+1] (u)
 r4 |= r5
 r4 = r4 << 8
 r5 = b[r1+2] (u)
 r4 |= r5
 r4 = r4 << 8
 r5 = b[r1+3] (u)
 r4 |= r5
 [r3++] = r4
 r1 = r1 + 4
 if (--r2 != 0) goto 1b
 r2 = 48
2:
 r4 = [r3+-60]
 r5 = r4 <> 7
 r6 = r4 <> 18
 r5 ^= r6
 r4 = r4 >> 3
 r5 ^= r4
 r4 = [r3+-8]
 r6 = r4 <> 17
 r7 = r4 <> 19
 r6 ^= r7
 r4 = r4 >> 10
 r6 ^= r4
 r5 += r6
 r4 = [r3+-28]
 r5 += r4
 r4 = [r3+-64]
 r5 += r4
 [r3++] = r5
 if (--r2 != 0) goto 2b
 r1 = sp + 0
 r2 = k
 r3 = 64
 r4 = [r0+0]
 r5 = [r0+4]
 r6 = [r0+8]
 r7 = [r0+12]
 r8 = [r0+16]
 r9 = [r0+20]
 r10 = [r0+24]
 r11 = [r0+28]
/* a..h in r4..r11. Accumulate T1 into dead h and T2 into T1
 * after updating d. Only r12 and r13 needed as temporaries. */
3:
 r12 = [r1++]
 r11 += r12
 r12 = [r2++]
 r11 += r12
 r12 = r9 ^ r10
 r12 &= r8
 r12 ^= r10
 r11 += r12
 r12 = r8 <> 6
 r13 = r8 <> 11
 r12 ^= r13
 r13 = r8 <> 25
 r12 ^= r13
 r11 += r12
 r7 += r11
 r12 = r5 ^ r6
 r12 &= r4
 r13 = r5 & r6
 r12 ^= r13
 r11 += r12
 r12 = r4 <> 2
 r13 = r4 <> 13
 r12 ^= r13
 r13 = r4 <> 22
 r12 ^= r13
 r12 += r11
 r11 = r10
 r10 = r9
 r9 = r8
 r8 = r7
 r7 = r6
 r6 = r5
 r5 = r4
 r4 = r12
 if (--r3 != 0) goto 3b
 r1 = [r0+0]
 r1 += r4
 [r0+0] = r1
 r1 = [r0+4]
 r1 += r5
 [r0+4] = r1
 r1 = [r0+8]
 r1 += r6
 [r0+8] = r1
 r1 = [r0+12]
 r1 += r7
 [r0+12] = r1
 r1 = [r0+16]
 r1 += r8
 [r0+16] = r1
 r1 = [r0+20]
 r1 += r9
 [r0+20] = r1
 r1 = [r0+24]
 r1 += r10
 [r0+24] = r1
 r1 = [r0+28]
 r1 += r11
 [r0+28] = r1
 sp += 256
 {r15-r4} = [sp++]
 rts
.size sha256_transform, .-sha256_transform
