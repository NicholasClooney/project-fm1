# M80 · Wi-Fi flasher size variants

Measures what makes the [m79 flasher](../m79-flasher/README.md) big and what each size cut costs. Build-time patches on the staged tree only: nothing under `wifi/m79-flasher/`, `m-apps/` or `phase*/` changes, and the default build stays byte-identical (SHA-256 `183eb92c...` dry, `008b5c4b...` write). Results: [results.md](results.md). Never run on a device.

Run from `experiments/fm1-ram-portal/` with `TOOLCHAIN` and `PI32V2_RUST` set (see the m79 README).

```sh
python3 -B wifi/m80-size/build_variant.py --opt server-bss,page-gz,link-o2 --write   # one build, output in scratch/m80/<name>/ (app, elf, map)
python3 -B wifi/m80-size/measure_all.py --only no-qr,one-font                       # singles, both modes, into scratch/m80/summary.json
python3 -B wifi/m80-size/measure_all.py --combo a,b,c a,b                           # combinations
python3 -B wifi/m80-size/sizemap.py scratch/m80/default-write/wifi.elf              # bytes per module group, top symbols
python3 -B wifi/m80-size/make_results.py                                            # results.md from summary.json
python3 -B wifi/m80-size/check.py                                                   # offline: every variant applies, gzip round trip
```

- `variants.py` is the registry: one function per option, each with a docstring saying what it breaks.
- `build_variant.py` reuses `m79-flasher/build.py`'s overlay, then applies the variants, so a variant is a diff on exactly the tree M79 builds.
- Output goes to the gitignored `scratch/m80/`, never to `scratch/m79-final/`. Do not commit built apps.
- Another worker owns `compress/` (packing and the unpacker); keep it separate.
