# Playback performance

Filling a path of 960 adjacent rectangles for each of seven waveforms dominated frame time in node-canvas. Splitting paths every 16 columns at device pixel boundaries keeps shared antialiased edges together. Time and beat updates also reuse text nodes.

Use the [test setup](../../README.md#test-changes) with local v3.4 audio and the site path configured in scratch/run.js. From the experiment directory run

```sh
cp tests/perf.js scratch/
(cd scratch && node --expose-gc perf.js trim light 960)
```

Node 25.3, canvas 3.2.5, jsdom 29.1.1, DPR 2. The simulated audio clock jumps by whole four-bar loops to sample the same passage near each minute mark. Each window warms up for 60 frames and times 300 callbacks at 60 simulated frames/s. Heap is JS heap after forced GC.

| Minute | Original median / p95 ms | Batched median / p95 ms | Original / batched heap MiB |
| --- | --- | --- | --- |
| 0 | 62.56 / 64.49 | 6.97 / 7.88 | 40.11 / 43.56 |
| 10 | 62.77 / 64.44 | 6.78 / 7.27 | 39.96 / 43.64 |
| 30 | 62.50 / 64.35 | 6.86 / 7.34 | 40.00 / 43.68 |
| 60 | 62.49 / 65.58 | 6.96 / 7.42 | 40.01 / 43.68 |

Both runs held 303 document nodes and one pending animation callback. The higher post-change heap stayed roughly flat. Progressive degradation was not reproduced. These samples skip intervening frames and exclude browser layout, compositing, native memory and real audio playback.
