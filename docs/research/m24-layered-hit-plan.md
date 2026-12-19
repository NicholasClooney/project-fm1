# M24 layered percussion hit: plan

Summary: the user hears several layers in the original opening hit of `sabgm_t0.wav`; our hybrid click is one layer. Decompose one clean hit into layers, synthesize each layer independently, stack them, render the opening with the stack plus the pair accent, and run blind round 4. Continues [M23-1](m23-1-percussion-plan.md).

## Inputs

- Blind-3 verdict: G+hybrid somewhat better than G; user: "B 好一些 感觉 但是感觉原版里面好几层".
- Known gaps: second hit of each pair is ~6 dB quieter in the original; the 9.1 s hit fits worse (ncc 0.71). Hybrid-balanced (d-16) was best single hit in blind-2.
- Read first: `m23-1-source-analysis.md`, `m23-1-g-vs-latest.md`, `docs/development/blind-listening.md`. Synth params in `scratch/m23-1-out/synth/`, frozen baseline `scratch/marinas-lab/baseline-G/`.

## Parts (sequential, one worker and worktree each)

| Part | Owns | Deliverable |
| --- | --- | --- |
| W1 decompose + synth | `tools/m24/`, `docs/research/m24-layered-hit.md` | Layer evidence (count, role of each: click, body, sub, noise, pitched; percussion separated from bass), per-layer small param files, `synthesized` layer WAVs, 2-4 renders of the opening (click+body, click+body+sub, full stack, full stack + pair accent) |
| W2 blind round | `tools/m24/blind_round.py`, round dir under `scratch/m24-out/blind-4/` | Blind page round with original reference, loudness-matched candidates and G+hybrid; served; URL sent to main; mapping unread by us until the verdict |

## Rules

- No sample playback, spectral reconstruction, per-frame memory or residual playback in synth; extraction only in analysis, labelled `extracted`/`separated`/`synthesized`.
- Audio, stems, renders stay out of git (`scratch/m24-out/`). FM1 hardware off. Tests run in background, injected clock.
- One variable per comparison where possible; layers added step by step.
- The scorer is low-end blind: no success claim from a metric.
- Idea recorded in `docs/product/ideas.md`; reviewer before landing; land with `--ff-only` after main approves.
