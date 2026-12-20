// Offline RAM receiver size fixture; never run or jump to a received image.
#define lab_stage ((volatile unsigned char *)0x01C40000u)
static unsigned int next_packet;
static volatile unsigned int complete_crc;
static int lab_feed(const uint8_t *p,unsigned n,uint8_t *ack){
 if(n!=269||p[0]!=125||p[1]!=70||p[2]!=77||p[3]>127||p[4]>127)return 0;
 unsigned seq=p[3]+128u*p[4],crc=~0u,expected=0;
 for(unsigned i=5;i<n;i++)if(p[i]>15)return 0;
 for(unsigned i=0;i<261;i++){crc^=p[i];for(int j=0;j<8;j++)crc=crc>>1^(0xedb88320u & -(crc&1));}
 for(int i=261;i<269;i++)expected=expected*16+p[i];
 if(~crc!=expected)return 0;
 if(seq==next_packet && seq<768){
  for(int j=0;j<128;j++)lab_stage[128*seq+j]=16*p[5+2*j]+p[6+2*j];
  if(++next_packet==768){
   unsigned sum=~0u;
   for(int i=0;i<98304;i++){sum^=lab_stage[i];for(int j=0;j<8;j++)sum=sum>>1^(0xedb88320u & -(sum&1));}
   complete_crc=~sum;
  }
 }
 ack[0]=125;ack[1]=70;ack[2]=77;ack[3]=next_packet%128;ack[4]=next_packet/128;
 return 1;
}
