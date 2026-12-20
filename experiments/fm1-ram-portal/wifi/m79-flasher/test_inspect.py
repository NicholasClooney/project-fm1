import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path("wifi/m79-flasher").resolve()))
import inspect_pkg  # noqa: E402


def fixture(case=""):
    return subprocess.check_output([sys.executable, "-B", "wifi/phase3/fixture.py", case])


class Inspect(unittest.TestCase):
    def test_plan_and_unknown_hash(self):
        with self.assertRaises(ValueError):
            inspect_pkg.inspect(fixture())
        report = inspect_pkg.inspect(fixture(), allow_unknown=True)
        self.assertEqual((report["first"], report["count"]), (0x4414, 143))
        self.assertEqual(report["write"], ["0x4000", "0x93000"])

    # Not covered here: trailing bytes in the name field. The device engine rejects them.
    def test_bad_packages(self):
        for case in ("ota", "short", "protected", "multi", "overflow"):
            with self.assertRaises(Exception, msg=case):
                inspect_pkg.inspect(fixture(case), allow_unknown=True)

    def test_real_layout(self):
        raw = subprocess.check_output([sys.executable, "-B", "wifi/m79-flasher/fixture_real.py"])
        report = inspect_pkg.inspect(raw, allow_unknown=True)
        self.assertEqual((report["identity"], report["members"]), ("FM-1_8600", ["flash.bin", "ota.bin"]))
        self.assertEqual((report["first"], report["count"]), (0x4414, 143))
        for case in ("ota-crc", "ota-type", "ota-offset", "three", "id-board", "total-long", "truncated"):
            bad = subprocess.check_output([sys.executable, "-B", "wifi/m79-flasher/fixture_real.py", case])
            with self.assertRaises(Exception, msg=case):
                inspect_pkg.inspect(bad, allow_unknown=True)

    def test_wrong_board(self):
        raw = bytearray(fixture())
        raw[47] ^= 1
        with self.assertRaises(ValueError):
            inspect_pkg.inspect(bytes(raw), allow_unknown=True)


if __name__ == "__main__":
    unittest.main()
