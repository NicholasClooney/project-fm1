"""Tests for t0_agent_markers.py (no audio, no page needed).

    python3 -I -m unittest discover -s tools -p 'test_t0_agent*.py'
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t0_agent_markers as markers

BAR = 2.4485
TRACK = {"id": "t0", "title": "sabgm_t0", "version": "Original", "duration": 71.11,
         "beatsPerBar": 4, "bars": [round(i * BAR, 4) for i in range(30)], "parts": []}


class UserImportsTheAgentMarkers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "track.json").write_text(json.dumps(TRACK))
        markers.main(root / "track.json", root / "out")
        self.data = json.loads((root / "out" / "t0-agent-markers.json").read_text())
        self.text = (root / "out" / "t0-agent-markers.txt").read_text().splitlines()

    def test_file_passes_the_page_import_rules(self):
        self.assertEqual(self.data["track"], "t0")
        self.assertEqual(len(self.data["notes"]), len(markers.MARKERS))
        for n in self.data["notes"]:
            self.assertEqual(list(n), ["seconds", "bar", "kind", "text", "part", "partName", "note",
                                       "done", "version"])
            self.assertTrue(0 <= n["seconds"] <= TRACK["duration"])
            self.assertIn(n["kind"], ("part", "note"))
            self.assertTrue(n["text"].strip() and len(n["text"]) <= 4000)
            self.assertLessEqual(len(n["partName"]), 80)
            self.assertEqual(n["version"], "Original")

    def test_page_would_not_drop_any_note_as_a_repeat(self):
        keys = {(n["kind"], n["seconds"], n["text"]) for n in self.data["notes"]}
        self.assertEqual(len(keys), len(self.data["notes"]))

    def test_every_note_is_marked_as_the_agents_and_settled_ones_are_done(self):
        for n in self.data["notes"]:
            self.assertTrue(n["text"].startswith("[agent] "))
            self.assertEqual(n["done"], n["text"].startswith("[agent] [settled] "))
            if not n["done"] and "open" in n["text"]:
                self.assertIn("Question", n["text"])
        self.assertEqual(sum(n["done"] for n in self.data["notes"]), 4)

    def test_notes_run_in_time_order_with_the_page_bar_numbers(self):
        times = [n["seconds"] for n in self.data["notes"]]
        self.assertEqual(times, sorted(times))
        by_time = {n["seconds"]: n["bar"] for n in self.data["notes"]}
        self.assertEqual((by_time[0.0], by_time[5.22], by_time[29.38], by_time[61.22]), (1, 3, 12, 26))

    def test_text_matches_the_page_copy_all_lines(self):
        self.assertEqual(self.text[0], "Track review notes: sabgm_t0, Original")
        self.assertEqual(len(self.text), len(markers.MARKERS) + 1)
        self.assertTrue(self.text[3].startswith("3) 0:05.22 (bar 3, beat 1.5) [Shaker] [New part]: [agent] "))
        self.assertTrue(self.text[6].startswith("6) 0:28.16 (bar 12, beat 3.0) [Flute-like lead] [Note]: "))
        self.assertTrue(self.text[13].startswith("13) 1:01.22 (bar 26, beat 1.0) [Triangle] [Note]: "))


class PageHelpers(unittest.TestCase):
    def test_time_reads_as_minutes_and_two_decimal_seconds(self):
        self.assertEqual(markers.fmt_time(0), "0:00.00")
        self.assertEqual(markers.fmt_time(63.66), "1:03.66")
        self.assertEqual(markers.fmt_time(59.999), "1:00.00")

    def test_track_without_a_grid_has_no_bar(self):
        self.assertEqual(markers.bar_beat({"bars": []}, 5.0), (None, None))
        text = markers.copy_all_text({**TRACK, "bars": []}, markers.notes({**TRACK, "bars": []}))
        self.assertIn("(No bar grid)", text)

    def test_marker_outside_the_track_is_refused(self):
        with self.assertRaises(ValueError):
            markers.notes({**TRACK, "duration": 60.0})


if __name__ == "__main__":
    unittest.main()
