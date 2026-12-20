import secrets,shutil,base64
import argparse, binascii, pathlib, subprocess, tempfile, os
P=pathlib.Path
MAC_FLASHER='/Applications/M-Flasher.app/Contents/MacOS/M-Flasher'
def find_flasher(is_file=lambda p:P(p).is_file(),which=shutil.which):
    return MAC_FLASHER if is_file(MAC_FLASHER) else which('m-flasher')
TAG=b'FM1-RAM-WIFI-V01'
def crc(b):
    return binascii.crc_hqx(b,0).to_bytes(2,'little')
def prepare(app,config,token=lambda:secrets.token_bytes(6)):
    code=app[:-8]
    if not 16<=len(app)<=0x4fd80 or app[-8:]!=b'APP1'+crc(code)+bytes([1,1]) or code.count(TAG)!=1:
        raise ValueError('Expected intact FM-1 portal APP1')
    off=code.index(TAG)+len(TAG)
    if code[off:off+97]!=bytes(97): raise ValueError('Invalid or already configured slot')
    fields={}
    for line in config.splitlines():
        if not line or line.startswith(b'#'):continue
        k,sep,v=line.partition(b'=')
        if not sep or k not in (b'ssid',b'password') or k in fields or any(c<32 or c>126 for c in v):
            raise ValueError('Use one ssid and password in printable ASCII')
        fields[k]=v
    ssid=fields.get(b'ssid',b'')
    key=fields.get(b'password',b'')
    if not 1<=len(ssid)<=32 or not 8<=len(key)<=63: raise ValueError('Expected SSID 1-32 and WPA2 password 8-63 bytes')
    code=code[:off]+ssid.ljust(33,b'\0')+key.ljust(64,b'\0')+code[off+97:]
    tag=b'FM1-LINK-SESSION00000000'
    if code.count(tag)!=1: raise ValueError('Expected one session slot')
    key=base64.urlsafe_b64encode(token())
    if key==b'00000000': raise ValueError('Refusing an all-zero session key, retry')
    code=code.replace(tag,tag[:16]+key)
    return code+b'APP1' +crc(code)+bytes([1,1])
def session_key(img):
    return img[img.index(b'FM1-LINK-SESSION')+16:][:8].decode()
def announce(img):
    key=session_key(img)
    return 'Session key: %s  open http://<IP on the FM-1 screen>/#%s'%(key,key)
def run(config,app,go):
    img=prepare(app.read_bytes(),config.read_bytes())
    print(announce(img))
    if not go:
        print('APP1 and config valid. Dry run only. This dry run key is not reused by --run.')
        return
    exe=find_flasher()
    if not exe: raise SystemExit('M-Flasher missing')
    with tempfile.TemporaryDirectory() as folder:
        path=P(folder)/'session.app'
        with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:f.write(img)
        subprocess.run([exe,'run-ram',str(path),'--addr','0x01C30000'],check=True)
def main():
    a=argparse.ArgumentParser()
    a.add_argument('config',type=P,nargs='?',default=P('wifi.txt'))
    a.add_argument('--run',action='store_true')
    args=a.parse_args()
    run(args.config,P(__file__).with_name('recovery.app'),args.run)
if __name__=='__main__':main()
