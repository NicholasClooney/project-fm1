#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "boot_lzma.h"
static uint16_t workspace[BOOT_LZMA_PROBS];
static uint8_t raw[0x50000], packed[0x50000], out[0x50000];
int main(void){
    uint32_t n,m;
    if(fread(&n,4,1,stdin)!=1||fread(&m,4,1,stdin)!=1 || !n||!m||n>sizeof raw||m>sizeof packed)return 1;
    if(fread(raw,1,n,stdin)!=n||fread(packed,1,m,stdin)!=m)return 2;
    if(!boot_lzma(out,n,packed,m,workspace)||memcmp(raw,out,n))return 3;
    if(boot_lzma(out,n,packed,m-1,workspace))return 4;
    printf("%zu",sizeof workspace);
}
