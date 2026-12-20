// Stand-in for startup cost only. No transfer to decompressed code.
typedef unsigned char B;
extern B zero_end[], output[], output_end[];
int unpack(const B *, unsigned, B *, unsigned);
volatile unsigned decoded;

void boot(void) {
    unsigned size = zero_end[0] | zero_end[1] << 8;
    decoded = unpack(zero_end, size, output, (unsigned)output_end - (unsigned)output);
}
