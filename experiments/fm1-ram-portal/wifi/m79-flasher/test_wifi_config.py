import os
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path("wifi/m79-flasher").resolve()))
import wifi_config  # noqa: E402

FAKE = b"# fake\nssid=Test Net\npassword=hunter22pass\n"


class Config(unittest.TestCase):
    def test_record_layout(self):
        r = wifi_config.record(*wifi_config.parse(FAKE))
        self.assertEqual(len(r), 113)
        self.assertEqual(r[:8], b"FM1WCFG1")
        self.assertEqual(r[9:11], bytes([8, 12]))
        self.assertEqual(r[12:20], b"Test Net")
        self.assertEqual(int.from_bytes(r[109:], "little"), zlib.crc32(r[:109]))

    def test_slot_image(self):
        ssid, key = wifi_config.parse(FAKE)
        s = wifi_config.slot(bytes(80000), ssid, key)
        self.assertEqual(len(s), 0x20000)
        self.assertEqual(s[80000:0x1F000], b"\xff" * (0x1F000 - 80000))
        self.assertEqual(s[0x1F000:0x1F071], wifi_config.record(ssid, key))
        with self.assertRaises(ValueError):
            wifi_config.slot(bytes(0x1F001), ssid, key)

    def test_bad_input(self):
        for bad in (b"ssid=\npassword=hunter22pass", b"ssid=a\npassword=short", b"ssid=a\nssid=b",
                    b"ssid=a\npassword=h\xc3\xa9llo123", b"wifi=x", b"ssid=" + b"x" * 33):
            with self.assertRaises(ValueError, msg=bad):
                wifi_config.parse(bad)
        wifi_config.parse(b"ssid=Open Net\n")  # open network

    def test_cli_private_file(self):
        with tempfile.TemporaryDirectory(dir="scratch") as tmp:
            src, out = Path(tmp) / "fake.txt", Path(tmp) / "sector.bin"
            src.write_bytes(FAKE)
            done = subprocess.run([sys.executable, "-B", "wifi/m79-flasher/wifi_config.py", src,
                                   "--out", out], capture_output=True, text=True, check=True)
            self.assertNotIn("hunter22pass", done.stdout)
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            self.assertEqual(len(out.read_bytes()), 4096)


if __name__ == "__main__":
    unittest.main()
