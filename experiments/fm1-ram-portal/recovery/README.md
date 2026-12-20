# Recovery

Recovery-region, compatibility and transport research. Offline only; it contains no flasher and no installable Recovery. Findings: [recovery overview](../docs/research/recovery-overview.md) and [layout review](../docs/research/layout-review.md).

- [lab/](lab/README.md): old pre-check and source adaptation tools, with the analyzer for per-version gaps. Decision: no general-purpose Recovery partition for now.
- [hub/](hub/): 530-entry firmware Hub catalogue screen with `delta.py` (see [hub screen](../docs/research/hub-catalog-screen.md)).
- [m60-transport/](m60-transport/README.md): offline comparison of BLE batching, compressed direct transfer and an on-demand Wi-Fi layer, modelled at 90,112 B.
- [historical-scripts/](historical-scripts/): old patch scripts kept for reference. Do not re-run them on already modified sources.
- `FM1-Analyzer.html`: offline comparison of two raw images.
- `boot-compression.py`: codec comparison used by [boot-compression](../docs/research/boot-compression.md).
