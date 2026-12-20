import subprocess,zxingcpp,qrcode,random
from PIL import Image
random.seed(1)
urls=['http://10.0.0.1/','http://192.168.1.123/','http://255.255.255.255/']+['http://'+'.'.join(str(random.randrange(256)) for _ in range(4))+'/' for i in range(100)]
urls=[u+'#TEST_123' for u in urls]
for url,line in zip(urls,subprocess.check_output(['./qrtest']+urls,text=True).splitlines(),strict=True):
 rows=list(map(int,line.split()))
 im=Image.new('L',(33,33),255)
 q=qrcode.QRCode(version=2,error_correction=qrcode.constants.ERROR_CORRECT_L,mask_pattern=0,border=0)
 q.add_data(url,optimize=0);q.make(fit=False)
 for y,row in enumerate(rows):
  for x in range(25):
   assert bool(row>>x&1)==q.modules[y][x],(x,y)
   if row>>x&1:im.putpixel((x+4,y+4),0)
 assert zxingcpp.read_barcode(im.resize((198,198),0)).text==url
print(len(urls),'passed')
