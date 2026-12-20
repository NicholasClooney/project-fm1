"""Run after both jieli.py probes in a fresh scratch directory."""
from pathlib import Path
import re
import unittest

from jieli import BOOT, OUT, check_sections


class LinkTests(unittest.TestCase):
    def test_reject_unpacked_code(self):
        text = "[ 1] .text PROGBITS 01c029d4 0009d4 0066bc 00 WAXMS 0 0 4\n"
        trim = "[ 2] .rf.text.cache.L2.rf_trim PROGBITS 01c09090 007090 00009a 00 AX 0 0 2\n"
        bss = "[ 3] .bss NOBITS 01c0912c 00712c 0010bc 00 WA 0 0 4\n"
        check_sections(text + bss)
        with self.assertRaises(ValueError):
            check_sections(text + trim + bss)

    def test_tables(self):
        stage0 = (BOOT / "stage0.bin").stat().st_size
        self.assertEqual(stage0, 2516)
        report = Path("docs/research/jieli-rf.md").read_text()
        rows = re.findall(r"^\| ([\w-]+) \| ((?:-?\d+ \| ){6}\d+) \|$", report, re.M)
        self.assertEqual(len(rows), 14)
        for name, row in rows:
            with self.subTest(case=name):
                layout = (OUT / (name + ".map")).read_text()
                end = int(re.search(r"^ *([0-9a-f]+) .* __ram_end = ", layout, re.M)[1], 16)
                raw = (OUT / (name + ".bin")).stat().st_size
                pack = (OUT / (name + ".pack")).stat().st_size
                total = stage0 + pack
                self.assertEqual(list(map(int, row.split(" | "))),
                                 [raw, pack, total, total - 19703, total - 16112,
                                  pack - 16172, end - 0x1c09300])

    def test_missing_services(self):
        for name, count in {"quick_start_wifi_trim": 6, "log-quick_start_wifi_trim": 5,
                            "wf_rf_init": 17, "wf_rf_common_init": 37, "bt_reload_trim": 120,
                            "bt_rf_init": 155, "get_wfa_pll_midbank": 1, "wfa_pll_bank_scan": 1}.items():
            with self.subTest(case=name):
                log = (OUT / (name + ".log")).read_text()
                missing = set(re.findall(r"undefined symbol: (\S+)", log))
                self.assertEqual(len(missing), count)
                if count == 1:
                    self.assertEqual(missing, {"printf"})


if __name__ == "__main__":
    unittest.main()
