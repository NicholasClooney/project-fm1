import unittest, hashlib, tempfile
from pathlib import Path
import flashmap as f


class Cases(unittest.TestCase):
    def test_half_open(self):
        self.assertFalse(f.overlap(0xb7000,0xb9000,0xb9000,0xdc000))
        self.assertFalse(f.overlap(0xdc000,0xde000,0xb9000,0xdc000))
        self.assertTrue(f.overlap(0xdb000,0xdd000,0xb9000,0xdc000))

    def test_comparison(self):
        self.assertEqual([f.inspect(p,0xb9000,0xdc000)['runtime_conflict_KiB']
                          for p in f.PROFILES],[0,0,8,140,140,140,140,132,136])

    def test_shrink(self):
        p=f.PROFILES[0]
        self.assertEqual(f.inspect(p,0xb9000,0xdc000,0xb9000)['status'],'UNKNOWN')
        self.assertEqual(f.inspect(p,0xb9000,0xdc000,0xba000)['status'],'BLOCK')

    def test_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'fm1.toml').write_text('name="M"')
            path=root/'app.h'
            path.write_text('#define APP_STORE_MAP {0xFC000u, 0xDC000u, 0xD8000u}')
            before=f.digest(path)
            self.assertEqual(f.inspect(f.source(root),0xb9000,0xdc000)['status'],'BLOCK')
            self.assertEqual(f.inspect(f.source(root),0xb9000,0xd8000)['status'],'UNKNOWN')
            self.assertEqual(f.digest(path),before)
            self.assertEqual(f.inspect(f.package(path),0xb9000,0xdc000)['status'],'UNKNOWN')
            path.write_text('#define APP_STORE_MAP {SOME_COMPUTED_VALUE}')
            with self.assertRaises(ValueError):
                f.source(root)

    def test_profile_keys(self):
        for p in f.PROFILES:
            if p['repo']:
                self.assertRegex(p['commit'],r'^[a-f0-9]{40}$')
            for ref in p['references'].values():
                self.assertRegex(ref['sha256'],r'^[a-f0-9]{64}$')

if __name__=='__main__':
    unittest.main()
