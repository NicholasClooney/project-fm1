"""Tests for t1_sample_review.py (no SoundFont and no game audio needed).

    scratch/venv/bin/python -I -m unittest discover -s tools -p 'test_t1_sample_review.py'
"""
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t1_sample_review as review

ROWS = [
    dict(name="low", label="Low hand drum <plain>", sample="Tom 3", bank="bank-a", settings="-5.3 st", distance=6.3,
         original="01_low_original.m4a", ours="01_low_ours.m4a", ab="01_low_ab.m4a",
         bars="1-2", hits=7, band="30-300 Hz", bars_original="01_low_bars_original.m4a", bars_ours="01_low_bars_ours.m4a",
         bars_ab="01_low_bars_ab.m4a", bars_solo="01_low_bars_solo.m4a",
         alts=[dict(sample="808 Tom", bank="bank-b", settings="-13.3 st", distance=4.6, file="01_low_alt1.m4a",
                    bars="01_low_bars_alt1.m4a")]),
    dict(name="swoop", label="Rising drum", sample="Tom 3", bank="bank-a", settings="+3.2 st", distance=None,
         original="03_swoop_original.m4a", ours="03_swoop_ours.m4a", ab="03_swoop_ab.m4a",
         bars="21-22", hits=4, band="30-300 Hz", bars_original="03_swoop_bars_original.m4a",
         bars_ours="03_swoop_bars_ours.m4a", bars_ab="03_swoop_bars_ab.m4a", bars_solo="03_swoop_bars_solo.m4a", alts=[]),
]


class Page(unittest.TestCase):
    def test_every_sound_has_a_row_with_its_three_players_and_verdicts(self):
        page = review.page(ROWS)
        self.assertEqual(page.count("<section data-sound="), 2)
        for row in ROWS:
            for key in ("bars_original", "bars_ours", "bars_ab", "bars_solo", "original", "ours", "ab"):
                self.assertIn('src="%s"' % row[key], page)
            for verdict in ("good", "close", "wrong"):
                self.assertIn('name="verdict-%s" value="%s"' % (row["name"], verdict), page)

    def test_a_ranked_candidate_can_be_played_and_picked(self):
        page = review.page(ROWS)
        self.assertIn('src="01_low_bars_alt1.m4a"', page)
        self.assertIn('src="01_low_alt1.m4a"', page)
        self.assertIn('name="pick-low" value="808 Tom / bank-b"', page)
        self.assertNotIn('name="pick-swoop"', page)  # nothing to pick where no candidate was ranked

    def test_the_bar_clips_come_first_and_single_hits_are_folded_away(self):
        row = review.page(ROWS).split("<section")[1]
        self.assertIn("bars 1-2, filtered to 30-300 Hz", row)
        self.assertIn("(7 hits)", row)
        fold = row.index("<details>")
        for name in ("01_low_bars_original.m4a", "01_low_bars_ours.m4a", "01_low_bars_ab.m4a", "01_low_bars_alt1.m4a"):
            self.assertLess(row.index(name), fold)
        for name in ("01_low_bars_solo.m4a", "01_low_original.m4a", "01_low_ours.m4a", "01_low_ab.m4a", "01_low_alt1.m4a"):
            self.assertGreater(row.index(name), fold)

    def test_the_page_shows_the_distance_or_says_there_is_no_template(self):
        page = review.page(ROWS)
        self.assertIn("template distance 6.3 dB", page)
        self.assertIn("no template", page)

    def test_the_page_is_self_contained_and_escapes_text(self):
        page = review.page(ROWS)
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)
        self.assertIn("Low hand drum &lt;plain&gt;", page)
        self.assertIn("localStorage", page)
        self.assertIn('id="copy"', page)


def strikes(voice, *bars):
    return [dict(voice=voice, bar=b) for b in bars]


class Bars(unittest.TestCase):
    def test_the_two_bars_in_a_row_with_most_hits_are_picked(self):
        notes = strikes("low", 1, 2, 22, 22, 23, 23, 23) + strikes("hat", 22, 22, 22, 22, 22, 22)
        self.assertEqual(review.best_bars(notes, "low"), (22, 23))

    def test_drum_only_bars_win_over_busier_bars_with_other_instruments(self):
        notes = strikes("low", 1, 9, 9, 9, 10, 10, 10)
        self.assertEqual(review.best_bars(notes, "low"), (1, 2))

    def test_bars_4_and_5_are_not_paired_and_the_earliest_pair_wins_a_tie(self):
        self.assertEqual(review.best_bars(strikes("low", 3, 4, 4, 5, 5, 5), "low"), (3, 4))
        self.assertEqual(review.best_bars(strikes("low", 24, 25, 25), "low"), (24, 25))
        self.assertEqual(review.best_bars(strikes("low", 2, 22), "low"), (1, 2))

    def test_a_sound_outside_the_drum_only_bars_still_gets_its_bars(self):
        self.assertEqual(review.best_bars(strikes("low", 9, 10, 10, 15), "low"), (9, 10))


class Alternatives(unittest.TestCase):
    def test_the_chosen_sample_and_unranked_rows_are_skipped(self):
        kit = SimpleNamespace(voices={"low": dict(name="low", bank="a", sample="Tom 3", shift_st=-5.3, pan=-0.5, gain_db=-12.0,
                                                  lowpass=160)})
        ranked = [dict(distance_db=4.6, bank="a", sample="Tom 3", shift_st=-5.3, decay=None, lag_ms=0.0),
                  dict(distance_db=None, bank="a", sample="By hand", shift_st=0.0, decay=None, lag_ms=0.0),
                  dict(distance_db=5.0, bank="b", sample="808 Tom", shift_st=-13.3, decay=0.06, lag_ms=1.0),
                  dict(distance_db=5.5, bank="b", sample="Conga", shift_st=-12.5, decay=None, lag_ms=0.0),
                  dict(distance_db=6.0, bank="b", sample="Third", shift_st=0.0, decay=None, lag_ms=0.0)]
        alts = review.alternatives(kit, "low", ranked)
        self.assertEqual([r["sample"] for r, _ in alts], ["808 Tom", "Conga"])
        voice = alts[0][1]
        self.assertEqual((voice["bank"], voice["shift_st"], voice["decay"], voice["offset_ms"], voice["pan"]),
                         ("b", -13.3, 0.06, 1.0, -0.5))
        self.assertNotIn("lowpass", voice)  # a candidate plays as it was ranked
        self.assertNotIn("decay", alts[1][1])


class Ranges(unittest.TestCase):
    def test_byte_ranges(self):
        self.assertEqual(review.byte_range("bytes=0-99", 1000), (0, 99))
        self.assertEqual(review.byte_range("bytes=900-", 1000), (900, 999))
        self.assertEqual(review.byte_range("bytes=-100", 1000), (900, 999))
        self.assertEqual(review.byte_range("bytes=0-5000", 1000), (0, 999))
        self.assertIsNone(review.byte_range(None, 1000))
        self.assertIsNone(review.byte_range("bytes=2000-3000", 1000))
        self.assertIsNone(review.byte_range("lines=1-2", 1000))

    def test_the_server_answers_a_range_with_just_those_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            data = bytes(range(256)) * 4
            (Path(folder) / "a.m4a").write_bytes(data)
            handler = lambda *a, **k: review.Handler(*a, directory=folder, **k)
            server = review.http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = "http://127.0.0.1:%d/a.m4a" % server.server_address[1]
                request = urllib.request.Request(url, headers={"Range": "bytes=10-19"})
                with urllib.request.urlopen(request, timeout=30) as r:
                    self.assertEqual(r.status, 206)
                    self.assertEqual(r.headers["Content-Range"], "bytes 10-19/1024")
                    self.assertEqual(r.headers["Content-Type"], "audio/mp4")
                    self.assertEqual(r.read(), data[10:20])
                with urllib.request.urlopen(url, timeout=30) as r:
                    self.assertEqual((r.status, r.read()), (200, data))
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=30)


if __name__ == "__main__":
    unittest.main()
