import unittest
import launch

SESSION=b'FM1-LINK-SESSION00000000'
CONFIG=b'ssid=test\npassword=testpass1\n'

def image(slot=True):
    code=b'x'*10+launch.TAG+bytes(97)+b'y'*10+(SESSION if slot else b'')
    return code+b'APP1'+launch.crc(code)+bytes([1,1])

class FindFlasher(unittest.TestCase):
    def test_prefers_the_macos_app(self):
        self.assertEqual(launch.find_flasher(lambda p:True,lambda n:'/bin/m-flasher'),launch.MAC_FLASHER)
    def test_falls_back_to_path(self):
        self.assertEqual(launch.find_flasher(lambda p:False,lambda n:'/bin/'+n),'/bin/m-flasher')
    def test_missing_everywhere(self):
        self.assertIsNone(launch.find_flasher(lambda p:False,lambda n:None))

class SessionKey(unittest.TestCase):
    def test_patches_the_key_and_keeps_the_crc_valid(self):
        out=launch.prepare(image(),CONFIG,lambda:b'\x01\x02\x03\x04\x05\x06')
        code=out[:-8]
        self.assertNotIn(SESSION,code)
        self.assertTrue(code.endswith(b'FM1-LINK-SESSION'+b'AQIDBAUG'))
        self.assertEqual(out[-8:],b'APP1'+launch.crc(code)+bytes([1,1]))
    def test_refuses_an_all_zero_key(self):
        with self.assertRaises(ValueError):
            launch.prepare(image(),CONFIG,lambda:b'\xd3\x4d\x34\xd3\x4d\x34')
    def test_refuses_a_missing_session_slot(self):
        with self.assertRaises(ValueError):
            launch.prepare(image(slot=False),CONFIG)
    def test_default_token_leaves_no_placeholder(self):
        self.assertNotIn(SESSION,launch.prepare(image(),CONFIG))

class Announce(unittest.TestCase):
    def test_shows_the_key_written_into_the_image(self):
        out=launch.prepare(image(),CONFIG,lambda:b'\x01\x02\x03\x04\x05\x06')
        self.assertEqual(launch.session_key(out),'AQIDBAUG')
        self.assertEqual(launch.announce(out),'Session key: AQIDBAUG  open http://<IP on the FM-1 screen>/#AQIDBAUG')
    def test_main_prints_on_stdout_only_for_a_dry_run(self):
        import io,contextlib,tempfile,pathlib,os
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d)
            (d/'wifi.txt').write_bytes(CONFIG)
            (d/'recovery.app').write_bytes(image())
            before=sorted(os.listdir(d))
            buf=io.StringIO()
            with contextlib.redirect_stdout(buf):
                launch.run(d/'wifi.txt',d/'recovery.app',False)
            self.assertEqual(sorted(os.listdir(d)),before)
            self.assertRegex(buf.getvalue(),r'Session key: [A-Za-z0-9_-]{8}  open http://')
            self.assertIn('Dry run only',buf.getvalue())

if __name__=='__main__':unittest.main()
