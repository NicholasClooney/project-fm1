import json
from tools.marinas.runner import Runner, Job, make_jobs
from tools.marinas.cluster import cluster_presets, rank_shared


def test_resume_skips_done_and_keeps_failures(tmp_path):
    calls = []

    def fn(job):
        calls.append(job.id)
        if job.id == "b":
            raise ValueError("boom")
        return {"params": {}, "scores": {}, "evals": 3, "seed": job.seed}

    jobs = [Job("a", "track", "x"), Job("b", "track", "y")]
    r = Runner(tmp_path, fn)
    assert r.run(jobs) == {"done": 1, "failed": 1, "skipped": 0, "deferred": 0}
    assert r.run(jobs)["skipped"] == 2 and calls == ["a", "b"]
    assert r.run(jobs, retry_failed=True)["failed"] == 1 and calls == ["a", "b", "b"]
    assert "boom" in json.loads((tmp_path / "b.json").read_text())["error"]


def test_deadline_defers(tmp_path):
    t = iter([0, 0, 1, 99, 99, 99, 99])
    r = Runner(tmp_path, lambda j: {}, clock=lambda: next(t))
    c = r.run([Job("a", "track", "x"), Job("b", "track", "y")], deadline=50)
    assert c["deferred"] == 1


def test_make_jobs_marinas_first():
    cat = {"classes": {"bass-sub": [{}], "drums-noisy": [{}]}}
    js = make_jobs(cat, seeds=(0, 1))
    assert js[0].target == "sabgm_t0" and len(js) == 2 + 4


def test_cluster_and_rank():
    b = {"decay": (0.0, 1.0), "ratio": (1.0, 5.0)}
    ps = [{"decay": .1, "ratio": 1.2}, {"decay": .12, "ratio": 1.3}, {"decay": .9, "ratio": 4.5}, {"decay": .85, "ratio": 4.8}]
    c = cluster_presets(ps, b, k=2)
    assert sorted(c["sizes"]) == [2, 2] and c["labels"][0] == c["labels"][1] != c["labels"][2]
    rec = {"status": "done", "job": {"kind": "class", "target": "bass-sub", "seed": 0, "id": "j"},
           "result": {"per_excerpt_scores": [{"onset": 1.0}, None, {"onset": 3.0}], "evals": 5}, "seconds": 2}
    row = rank_shared([rec])[0]
    assert row["coverage"] == 2 / 3 and row["worst"]["onset"] == 3.0 and row["median"]["onset"] == 2.0
