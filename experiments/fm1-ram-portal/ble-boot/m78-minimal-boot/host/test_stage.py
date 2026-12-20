"""Run the sender's bytes through the stage's real ATT and SHA code (host build of ram/main.c)."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import send

BOOT = Path(__file__).resolve().parents[1]
CLANG = shutil.which("clang")


def build(tmp, pin_hex):
    exe = Path(tmp) / "host_test"
    pin = ",".join("0x" + pin_hex[i:i + 2] for i in range(0, 64, 2))
    cmd = [CLANG, "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-O1", "-fsanitize=undefined",
           "-fno-sanitize-recover=all", "-DHOST", "-DM78_DISCOVERY", "-DM78_NAME",
           "-DPAYLOAD_LENGTH=%d" % send.STUB_LENGTH, "-DPAYLOAD_PIN=" + pin,
           "-I", str(BOOT / "stage"), "-I", str(BOOT.parent / "m53-boot/boot"), "-I", str(BOOT / "ram"), str(BOOT / "ram/host_test.c"), str(BOOT / "stage/link-min.c"),
           str(BOOT / "stage/probe.c"), "-o", str(exe)]
    subprocess.check_call(cmd)
    return exe


@unittest.skipUnless(CLANG, "host clang needed")
class StageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="m78-stage.", dir="scratch" if Path("scratch").is_dir() else None)
        cls.good = build(cls.tmp.name, send.sha256_hex(send.stub_payload()))
        cls.bad = Path(cls.tmp.name) / "bad"
        cls.bad.mkdir()
        cls.badexe = build(cls.bad, "00" * 32)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def feed(self, exe, values):
        text = "".join(v.hex() + "\n" for v in values)
        r = subprocess.run([str(exe), "feed"], input=text, capture_output=True, text=True, check=True)
        return r.stdout.splitlines()

    def test_self_test_bands_all_green(self):
        out = subprocess.run([str(self.good), "bands"], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, ["07e0"] * 5)

    def test_wrong_pin_shows_red_sha_band(self):
        out = subprocess.run([str(self.badexe), "bands"], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, ["07e0", "07e0", "07e0", "f800", "07e0"])

    def test_sender_bytes_accepted_and_sha_matches(self):
        lines = self.feed(self.good, list(send.chunk_writes(send.stub_payload())))
        self.assertEqual(set(lines[:-1]), {"5 01 00 04 00 13"})
        self.assertEqual(lines[-1], "offset 1024 sha ok")

    def test_duplicate_chunk_is_acked_without_change(self):
        v = list(send.chunk_writes(send.stub_payload()))
        lines = self.feed(self.good, v[:3] + [v[2]] + v[3:])
        self.assertEqual(lines[-1], "offset 1024 sha ok")
        self.assertEqual(lines[3], lines[2])

    def test_skipped_chunk_is_refused_and_sha_bad(self):
        v = list(send.chunk_writes(send.stub_payload()))
        lines = self.feed(self.good, v[:2] + v[3:])
        self.assertEqual(lines[1], "5 01 00 04 00 13")
        self.assertNotEqual(lines[2], "5 01 00 04 00 13", lines[:4])
        self.assertTrue(lines[-1].endswith("bad"))

    def test_tampered_payload_fails_sha(self):
        p = bytearray(send.stub_payload())
        p[500] ^= 1
        lines = self.feed(self.good, list(send.chunk_writes(bytes(p))))
        self.assertEqual(lines[-1], "offset 1024 sha bad")


if __name__ == "__main__":
    unittest.main()
