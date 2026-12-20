import qrcode
q=qrcode.QRCode(version=2,error_correction=qrcode.constants.ERROR_CORRECT_L,mask_pattern=0)
q.map_data=lambda *a:None
q.makeImpl(False,0)
def row(f):return '['+','.join(hex(sum(1<<i for i,v in enumerate(r) if f(v)))+'u32' for r in q.modules)+']'
open('template.in','w').write('('+row(bool)+','+row(lambda x:x is not None)+')')
