import sys,lzma,pathlib
for path in sys.argv[1:]:
 b=pathlib.Path(path).read_bytes()
 c=lzma.compress(b,format=lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,preset=9|lzma.PRESET_EXTREME,dict_size=1<<20,lc=1,lp=1,pb=1)])
 print(path,len(b),len(c),65536-len(c))
