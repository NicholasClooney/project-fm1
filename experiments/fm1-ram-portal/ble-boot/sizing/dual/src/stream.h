/* Lab receiver. Fixed 200 KiB test object. CRC detects accidents, NOT authentication. */
enum { LAB_SECTOR=4096, LAB_COUNT=50, LAB_CHUNK=128, LAB_PKT=269 };
static uint32_t lab_crc(const uint8_t *p,unsigned n){
    uint32_t c=~0u;
    while(n--){c^=*p++;for(int j=0;j<8;j++) c=(c>>1)^((c&1)?0xedb88320u:0);}
    return ~c;
}
static uint8_t stage[LAB_SECTOR];
static unsigned expected;
static volatile uint32_t stream_result;
#if LAB==5
/* Null backend on PI32. Host tests bind only a simulated flash. */
struct lab_backend {
    int (*read)(unsigned,uint8_t*);
    int (*replace)(unsigned,const uint8_t*);
    int (*record)(unsigned);
    const uint32_t *trusted_crc;
};
static struct lab_backend volatile ops;
static uint8_t scratch[LAB_SECTOR];
static int lab_commit(unsigned i, uint32_t crc){
    if(i>=LAB_COUNT || !ops.read || !ops.replace || !ops.record || !ops.trusted_crc ||
       ops.trusted_crc[i]!=crc)return 0;
    unsigned offset=0x4000u+i*LAB_SECTOR;
    if(offset+LAB_SECTOR>0x93000u || !ops.read(offset,scratch))return 0;
    if(lab_crc(scratch,LAB_SECTOR)!=crc){
        if(!ops.replace(offset,stage)||!ops.read(offset,scratch)||lab_crc(scratch,LAB_SECTOR)!=crc)return 0;
    }
    return ops.record(i+1);
}
#endif
/* Each payload byte as two nibbles for MIDI. Offset in chunks. */
static int lab_feed(const uint8_t *p,unsigned n,uint8_t *ack){
    if(n!=LAB_PKT||p[0]!=125||p[1]!=70||p[2]!=77||p[3]>127||p[4]>127)return 0;
    unsigned seq=p[3]+128u*p[4];
    uint32_t crc=0;
    for(int i=5;i<LAB_PKT;i++)if(p[i]>15)return 0;
    for(int i=261;i<269;i++)crc=crc*16+p[i];
    if(lab_crc(p,261)!=crc)return 0;
    if(seq==expected && seq<LAB_COUNT*32){
        unsigned pos=seq%32*LAB_CHUNK;
        for(int i=0;i<128;i++)stage[pos+i]=16*p[5+i*2]+p[6+i*2];
        if(pos==LAB_SECTOR-LAB_CHUNK){
            uint32_t sum=lab_crc(stage,LAB_SECTOR);
#if LAB==5
            if(!lab_commit(seq/32,sum))return 0;
#endif
            stream_result=sum;
        }
        expected++;
    }
    ack[0]=125;ack[1]=70;ack[2]=77;ack[3]=expected%128;ack[4]=expected/128;
    return 1;
}
