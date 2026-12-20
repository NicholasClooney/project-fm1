from pathlib import Path
import ctypes as c,tempfile,subprocess,zlib
src=(Path(__file__).parent/'bench/src/stream.h').read_text().replace('#define lab_stage ((volatile unsigned char *)0x01C40000u)','static volatile unsigned char lab_stage[98304];')
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'check.c'
 p.write_text('#include <stdint.h>\n'+src+'\nint feed(const uint8_t*p,unsigned n){uint8_t a[5];return lab_feed(p,n,a)?a[3]+128*a[4]:-1;} unsigned sum(void){return complete_crc;}')
 subprocess.run(['cc','-shared','-fPIC','-O2',str(p),'-o',td+'/test.so'],check=True)
 lib=c.CDLL(td+'/test.so');lib.sum.restype=c.c_uint
 data=bytes(range(256))*384
 def packet(i):
  def nib(b):return bytes(int(x,16) for x in b.hex())
  x=b'\x7dFM'+bytes([i%128,i//128])+nib(data[i*128:i*128+128])
  return x+nib(zlib.crc32(x).to_bytes(4,'big'))
 assert lib.feed(packet(1),269)==0 and lib.feed(packet(0),268)==-1
 assert lib.feed(packet(0)[:-1]+b'\xff',269)==-1
 for i in range(768):
  a=packet(i)
  assert lib.feed(a,269)==i+1 and lib.feed(a,269)==i+1
 assert lib.sum()==zlib.crc32(data)
 print('PASS 768 packets, duplicate, malformed, out-of-order, CRC32',hex(lib.sum()))
