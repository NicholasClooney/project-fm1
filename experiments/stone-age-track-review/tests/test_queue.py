"""The listening queue as its users meet it: a worker adds an item, the user answers on
the page's server, the answer lands in a file and later in the ledger.

    python3 -I -m unittest discover -s tests -p 'test_*.py'

No audio is played and no window opens. Time is an injected clock.
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import listening_queue as lq  # noqa: E402
import queue_add  # noqa: E402
import queue_import_m95  # noqa: E402
import queue_server  # noqa: E402
import verdicts_settle  # noqa: E402

START = 1798185600  # 2026-12-25 08:00:00 UTC


class Clock:
    def __init__(self):
        self.t = START

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


class QueueFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.data = self.dir / "queue"
        self.verdicts = self.dir / "verdicts.jsonl"
        self.clock = Clock()
        self.notes = []
        for name in ("orig.m4a", "ours.m4a", "other.m4a"):
            (self.dir / name).write_bytes(b"0123456789" * 10)

    def serve(self, notify=None):
        server = queue_server.make_server(site=ROOT / "site", data=self.data, verdicts=self.verdicts,
                                          port=0, now=self.clock, notify=notify)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_address[1]}"

    def get(self, path, headers=None):
        request = urllib.request.Request(self.base + path, headers=headers or {})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, response.read(), dict(response.headers)
        except urllib.error.HTTPError as error:
            return error.code, error.read(), dict(error.headers)

    def post(self, payload):
        raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        request = urllib.request.Request(self.base + "/api/verdict", data=raw,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def add(self, *extra):
        return queue_add.main(["--data", str(self.data), "--mission", "M95",
                               "--question", "Which conga is closer?", "--ref", str(self.dir / "orig.m4a"),
                               "--a", str(self.dir / "ours.m4a"), "--b", str(self.dir / "other.m4a"), *extra])

    def queue(self):
        return json.loads(self.get("/api/queue")[1])

    def test_a_worker_adds_an_item_and_the_user_answers_it(self):
        self.assertEqual(self.add("--default", "A", "--owner", "worker-1"), 0)
        self.serve(notify=self.notes.append)
        item = self.queue()["items"][0]
        self.assertEqual((item["mission"], item["question"], item["default"], item["verdict"]),
                         ("M95", "Which conga is closer?", "A", None))
        for key in ("ref", "a", "b"):  # the page can play every file it was given
            status, body, _ = self.get("/queue-data/" + item["files"][key]["src"])
            self.assertEqual((status, len(body)), (200, 100))

        status, body = self.post({"target": item["id"], "verdict": "B", "note": "B 更像\n原版"})
        self.assertEqual(status, 200)
        stored = [json.loads(line) for line in self.verdicts.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(stored), 1)
        self.assertEqual((stored[0]["verdict"], stored[0]["note"], stored[0]["at"], stored[0]["mission"]),
                         ("B", "B 更像 原版", "2026-12-25T08:00:00Z", "M95"))
        self.assertEqual(self.queue()["items"][0]["verdict"]["verdict"], "B")
        self.assertEqual(self.notes[0]["owner"], "worker-1")  # the optional notifier heard about it

        self.clock.advance(120)  # a changed mind: the file keeps both, the page shows the last
        self.post({"target": item["id"], "verdict": "same"})
        self.assertEqual(len(self.verdicts.read_text(encoding="utf-8").splitlines()), 2)
        self.assertEqual(self.queue()["items"][0]["verdict"]["verdict"], "same")

    def test_a_round_that_failed_its_check_is_still_shown_with_the_result(self):
        self.add("--check", "template distance 9.1 dB, limit 6", "--check-status", "fail")
        self.serve()
        self.assertEqual(self.queue()["items"][0]["check"],
                         {"status": "fail", "text": "template distance 9.1 dB, limit 6"})

    def test_the_page_works_when_the_notifier_breaks(self):
        self.add()

        def broken(row):
            raise RuntimeError("tmux is not running")
        self.serve(notify=broken)
        self.assertEqual(self.post({"target": "m95-which-conga-is-closer", "verdict": "A"})[0], 200)
        self.assertEqual(len(lq.read_jsonl(self.verdicts)), 1)

    def test_answers_that_make_no_sense_are_refused_and_not_stored(self):
        queue_add.main(["--data", str(self.data), "--mission", "M1", "--question", "Is it right?",
                        "--a", str(self.dir / "ours.m4a"), "--id", "solo"])
        self.serve()
        for payload in ({"target": "solo", "verdict": "maybe"}, {"target": "solo", "verdict": "B"},
                        {"target": "nothing", "verdict": "A"}, {"target": "t0/e01", "verdict": "new"},
                        b"not json", ["A"]):
            self.assertEqual(self.post(payload)[0], 400, payload)
        self.assertFalse(self.verdicts.exists())

    def test_only_the_site_and_queue_audio_can_be_fetched(self):
        self.add()
        (self.dir / "secret.txt").write_text("x")
        self.serve()
        for path in ("/queue-data/queue.jsonl", "/queue-data/../secret.txt", "/queue-data/media/../../secret.txt",
                     "/..%2f..%2fAGENTS.md", "/api/verdict"):
            self.assertEqual(self.get(path)[0], 404, path)
        self.assertEqual(self.get("/queue.html")[0], 200)
        status, body, headers = self.get("/queue-data/media/m95-which-conga-is-closer/a.m4a", {"Range": "bytes=10-19"})
        self.assertEqual((status, body, headers["Content-Range"]), (206, b"0123456789", "bytes 10-19/100"))

    def test_queue_add_refuses_what_it_cannot_play(self):
        (self.dir / "notes.txt").write_text("x")
        for bad in (["--a", str(self.dir / "notes.txt")], ["--a", str(self.dir / "missing.m4a")],
                    ["--a", str(self.dir / "ours.m4a"), "--default", "B"]):
            self.assertEqual(queue_add.main(["--data", str(self.data), "--mission", "M1", "--question", "q", *bad]), 2)
        self.assertEqual(lq.read_jsonl(self.data / "queue.jsonl"), [])
        self.assertEqual(self.add(), 0)
        self.assertEqual(self.add("--id", "m95-which-conga-is-closer"), 2)  # the same id twice
        self.assertEqual(self.add(), 0)  # the same question again gets its own id
        self.assertEqual([i["id"] for i in lq.read_jsonl(self.data / "queue.jsonl")],
                         ["m95-which-conga-is-closer", "m95-which-conga-is-closer-2"])

    def test_settled_verdicts_reach_the_ledger_once(self):
        self.add()
        self.serve()
        doc = self.dir / "ear-verdicts.md"
        doc.write_text("# Ear verdicts\n\n## t1\n\n| Date |\n|---|\n\n## Built and not yet heard\n\n- something\n")
        self.post({"target": "m95-which-conga-is-closer", "verdict": "A", "note": "A | 更 deep"})
        settle = lambda: verdicts_settle.settle(self.verdicts, doc, now=self.clock)  # noqa: E731
        self.assertEqual(settle(), [])  # just answered: the user may still change it
        self.clock.advance(11 * 60)
        self.assertEqual(len(settle()), 1)
        text = doc.read_text()
        self.assertIn("| 2026-12-25, 08:00 | M95 | Which conga is closer? | A | A \\| 更 deep | "
                      "queue page, `m95-which-conga-is-closer` 2026-12-25T08:00:00Z |", text)
        self.assertLess(text.index("## Listening queue"), text.index("## Built and not yet heard"))
        self.assertEqual(settle(), [])  # copied once
        self.post({"target": "m95-which-conga-is-closer", "verdict": "B"})
        self.clock.advance(11 * 60)
        self.assertEqual(len(settle()), 1)  # a later answer is a new row under the first
        rows = [line for line in doc.read_text().splitlines() if line.startswith("|") and "queue page" in line]
        self.assertEqual([row.split(" | ")[3] for row in rows], ["A", "B"])
        self.assertTrue(doc.read_text().rstrip().endswith("- something"))

    def test_the_m95_two_bar_review_becomes_queue_items(self):
        review = self.dir / "review"
        review.mkdir()
        for name in ("01_low_bars_original", "01_low_bars_ours", "01_low_bars_alt1", "01_low_original"):
            (review / f"{name}.m4a").write_bytes(b"x")
        player = '<div class="p"><span>{}</span><audio controls preload="none" src="{}.m4a"></audio></div>'
        (review / "index.html").write_text(
            '<section data-sound="low">\n<h2>low <small>Low hand drum</small></h2>\n'
            '<p class="m">Standard Tom 3. template distance 6.3 dB.</p>\n'
            + player.format("Original, bars 1-2", "01_low_bars_original") + player.format("Ours alone", "01_low_bars_ours")
            + player.format("Other: 808 Tom 5 &amp; co", "01_low_bars_alt1")
            + "<details><summary>single hits</summary>" + player.format("Original hit", "01_low_original")
            + "</details>\n</section>")
        added = queue_import_m95.import_review(review, self.data, now=self.clock)
        self.assertEqual([(i["id"], i["default"], sorted(i["files"])) for i in added],
                         [("m95-low", "same", ["a", "b"]), ("m95-low-alt1", "A", ["a", "b", "ref"])])
        self.assertEqual(added[1]["files"]["b"]["label"], "Other: 808 Tom 5 & co")
        self.assertEqual(added[0]["check"]["text"], "Standard Tom 3. template distance 6.3 dB.")

    def test_a_rebuilt_review_supersedes_the_old_items_and_keeps_their_verdicts(self):
        review = self.dir / "review"
        review.mkdir()
        for name in ("01_low_bars_original", "01_low_bars_ours"):
            (review / f"{name}.m4a").write_bytes(b"old")
        player = '<div class="p"><span>{}</span><audio controls preload="none" src="{}.m4a"></audio></div>'
        page = ('<section data-sound="low">\n<h2>low <small>Low hand drum</small></h2>\n<p class="m">{}</p>\n'
                + player.format("Original, bars {}", "01_low_bars_original")
                + player.format("Ours", "01_low_bars_ours") + "\n</section>")
        (review / "index.html").write_text(page.format("distance 6.3 dB", "1-2"))
        queue_import_m95.import_review(review, self.data, now=self.clock)
        self.add("--id", "other-question")  # the same mission's other items are left alone
        self.serve()
        self.post({"target": "m95-low", "verdict": "A", "note": "heard before the fix"})

        (review / "01_low_bars_ours.m4a").write_bytes(b"new")
        (review / "index.html").write_text(page.format("distance 4.0 dB", "22-23"))
        self.clock.advance(600)
        added = queue_import_m95.import_review(review, self.data, round_name="r2", now=self.clock)
        self.assertEqual([i["id"] for i in added], ["m95-r2-low"])
        items = {i["id"]: i for i in self.queue()["items"]}
        self.assertEqual(list(items), ["m95-low", "other-question", "m95-r2-low"])  # nothing was removed
        self.assertEqual(items["m95-low"]["superseded"],
                         {"reason": "replaced by round r2", "at": "2026-12-25T08:10:00Z"})
        self.assertEqual(items["m95-low"]["verdict"]["note"], "heard before the fix")
        self.assertIsNone(items["other-question"]["superseded"])
        self.assertIsNone(items["m95-r2-low"]["superseded"])
        self.assertEqual(items["m95-r2-low"]["files"]["a"]["label"], "Original, bars 22-23")
        self.assertEqual(self.get("/queue-data/" + items["m95-r2-low"]["files"]["b"]["src"])[1], b"new")
        self.assertEqual(self.get("/queue-data/" + items["m95-low"]["files"]["b"]["src"])[1], b"old")

    def test_tmux_notes_are_optional(self):
        calls = []
        row = {"target": "x", "verdict": "A", "owner": "worker-1", "mission": "M95", "kind": "item", "note": "ok"}
        self.assertIsNone(queue_server.tmux_notifier("me", which=lambda name: None))  # tmux-agents absent
        self.assertIsNone(queue_server.tmux_notifier(None, which=lambda name: "/bin/tmux-ask"))  # not asked for
        notify = queue_server.tmux_notifier("me", run=lambda command, **kw: calls.append(command),
                                            which=lambda name: "/bin/tmux-ask")
        notify(row)
        notify({**row, "owner": ""})  # nobody to tell
        self.assertEqual(calls, [["tmux-ask", "--from", "me", "--note", "worker-1", "--mission", "M95",
                                  "ear verdict: M95 x: A | ok"]])


if __name__ == "__main__":
    unittest.main()
