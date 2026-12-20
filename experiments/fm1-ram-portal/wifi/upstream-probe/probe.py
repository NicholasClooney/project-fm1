import socket,sys,zlib
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
s.connect((sys.argv[1] if len(sys.argv)>1 else '127.0.0.1',37111))
s.settimeout(.4)
magic=b'\x7dFM'
def ack(i):return magic+bytes([i%128,i//128])
def send(p,a):
 for _ in range(6):
  s.send(p)
  try:
   if s.recv(512)==a:return
  except socket.timeout:pass
 raise RuntimeError('No expected ACK')
def packet(i):
 p=ack(i)+bytes(int(x,16) for x in data[128*i:128*i+128].hex())
 return p+bytes(int(x,16) for x in '%08x'%zlib.crc32(p))
data=bytes((i*17+i//128)%256 for i in range(204800))
send(ack(1),ack(129))
send(packet(1),ack(0))
bad=bytearray(packet(0))
bad[5]^=1
s.send(bad)
try:s.recv(512)
except socket.timeout:pass
else:raise RuntimeError('bad CRC accepted')
for i in range(1600):
 send(packet(i),ack(i+1))
 if i==0:send(packet(i),ack(1))
print('sender %08X'%zlib.crc32(data))
