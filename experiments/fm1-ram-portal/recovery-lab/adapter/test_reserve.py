import unittest,tempfile
from pathlib import Path
from reserve import layout
class Cases(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
  self.d=Path(t.name)
  (self.d/'fm1.toml').write_text('')
  (self.d/'app.h').write_text('#define APP_STORE_MAP {0xFC000u,0xDC000u,0xD8000u}\n')
 def test_no_move(self):
  a,b,*_=layout(self.d,0xb9000,0xd8000);self.assertEqual(a,b)
 def test_move(self):
  a,b,*_=layout(self.d,0xb9000,0xd9000,[0xde000]);self.assertEqual(b[2],0xda000)
 def test_no_space(self):
  with self.assertRaises(ValueError):layout(self.d,0xb9000,0xdc000,[0xde000,*range(0x97000,0xb9000,8192)])
 def test_raw(self):
  (self.d/'app.c').write_text('plat_data_erase(x);')
  with self.assertRaises(ValueError):layout(self.d,0xb9000,0xdc000)
 def test_extension(self):
  (self.d/'fm1.toml').write_text('app_end=0xd0000')
  with self.assertRaises(ValueError):layout(self.d,0xb9000,0xdc000)
 def test_map(self):
  (self.d/'app.h').write_text('#define APP_STORE_MAP {START}\n')
  with self.assertRaises(ValueError):layout(self.d,0xb9000,0xdc000)
