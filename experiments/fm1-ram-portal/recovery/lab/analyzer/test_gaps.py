import contextlib
import io
import json
import unittest

import gaps
from flashmap import PROFILES, S

SIZES = dict(slim=8*S, full=16*S)


def target(**changes):
    row = dict(id="a", version="1", rank=1, installs=12, sha256="abc",
               evidence="fixture", refs=[], unknowns=["partial"], install_end=None,
               windows=[(0x93000, 0xE0000)], claims=[(0xDC000, 0xE0000, "panel")])
    return row | changes


class ScanTests(unittest.TestCase):
    def test_round_merge_and_fragment(self):
        row = target(windows=[(0x92001, 0xA8FFF)], claims=[
            (0x9C000, 0x9E001, "store"), (0x9D001, 0xA0000, "sample"),
            (0x9BFFF, 0x9C000, "resource")])
        result = gaps.scan(row, SIZES)
        self.assertEqual([(g["start"], g["end"]) for g in result["gaps"]],
                         [(0x93000, 0x9B000), (0xA0000, 0xA8000)])
        self.assertEqual(result["largest"]["start"], 0x93000)
        self.assertEqual(result["fits"], dict(slim=2, full=0))
        self.assertEqual(result["largest"]["fits"]["slim"],
                         dict(first=0x93000, last=0x93000, count=1))

    def test_map_guards(self):
        for change in (dict(windows=[(-1, S)]), dict(claims=[(0, gaps.LIMIT+1, "bad")]),
                       dict(install_end=1), dict(windows=[(S, S)])):
            with self.assertRaises(ValueError):
                gaps.scan(target(**change), SIZES)
        result = gaps.scan(target(windows=[(0, gaps.LIMIT)], install_end=0x93000), SIZES)
        self.assertEqual([(g["start"], g["end"]) for g in result["gaps"]],
                         [(0x93000, 0xDC000), (0xE0000, 0xE9000), (0xFC000, gaps.LIMIT)])
        for change in (dict(windows=None), dict(claims=[]), dict(claims=None)):
            self.assertIsNone(gaps.scan(target(**change), SIZES)["fits"])

    def test_sleep_shrink(self):
        profile = next(p for p in PROFILES if p["name"] == "Tidepool Sleep 3")
        row = target(install_end=int(profile["install_end"], 0),
                     claims=[(int(a, 0), int(b, 0), r) for a, b, r in profile["claims"]])
        result = gaps.scan(row, SIZES, target(install_end=0xCE000))
        largest = result["largest"]
        self.assertEqual((largest["start"], largest["end"], largest["kib"]),
                         (0xB9000, 0xDC000, 140))
        self.assertEqual(result["fits"], dict(slim=28, full=20))
        self.assertEqual(result["fits"], gaps.scan(row, SIZES)["fits"])
        tail = next(w for w in largest["warnings"] if w["kind"] == "tail_cleanup")
        self.assertEqual(tail["kib"], 84)
        self.assertEqual(tail["affected"]["slim"]["count"], 21)

    def test_transition_categories(self):
        old = target(claims=[(0x94000, 0x95000, "samples"), (0x95000, 0x96000, "erase: OTA")])
        row = target(claims=[(0x92000, 0x93000, "write: resource")])
        result = gaps.scan(row, SIZES, old, gaps.previous_loader("0x92000:8192"))
        self.assertIsNone(result["transition"]["tail_cleanup"])
        self.assertEqual(len(result["transition"]["previous_loader_hits"]), 1)
        hits = result["largest"]["warnings"]
        self.assertEqual([h["kind"] for h in hits], ["old_data", "old_erase", "new_copy"])
        self.assertEqual(hits[-1]["affected"]["full"]["count"], 1)

    def test_report(self):
        inputs = [target(id="b", rank=2, installs=None, windows=None,
                         provisional=target(windows=[(0xB0000, 0xB8000)])),
                  target(rank=None), target(windows=[(0x93000, 0x9B000)])]
        data = gaps.report(inputs, dict(slim=32, full=65))
        self.assertEqual(data["rounded_kib"]["full"], 68)
        a, b = data["hub"]
        self.assertEqual(a["largest"]["start"], 0x93000)
        self.assertEqual(b["provisional"]["largest"]["start"], 0xB0000)
        self.assertIsNone(b["gaps"])
        counts = data["coverage"]["catalog"]
        self.assertEqual(counts["strict"]["full"]["zero_in_windows"]["known_installs"], 12)
        self.assertEqual(counts["strict"]["slim"]["unknown"]["rows"], 1)
        self.assertEqual(counts["provisional"]["slim"]["candidate"]["missing_installs"], 1)
        self.assertFalse(json.loads(json.dumps(data))["install_authorized"])
        with contextlib.redirect_stdout(io.StringIO()) as output:
            gaps.display(data)
        self.assertIn("provisional", output.getvalue())
        with self.assertRaises(ValueError):
            gaps.report(inputs, {"full": 64}, "missing")
