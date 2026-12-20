# Sizing probes

Shared offline size fixtures for the BLE boot chain. Run from the experiment root, for example `python3 ble-boot/sizing/slim/check.py`. Nothing here ran on a device.

- [radio/](radio/): PI32v2 radio, BLE and RAM-layout probes (`measure.py`, `rf_size.py`, `ram_layout.py`, `jieli.py`, `rf-links.py`) with results. Used by [ble-budget](../../docs/research/ble-budget.md), [rf-minimization](../../docs/research/rf-minimization.md), [jieli-rf](../../docs/research/jieli-rf.md) and [ram-layout](../../docs/research/ram-layout.md). Also covers the older UDP Wi-Fi image link.
- [slim/](slim/): size fixture for receiving code over BLE MIDI SysEx into RAM. See [slim-wireless-loader](../../docs/research/slim-wireless-loader.md).
- [bench/](bench/README.md): the older A-E recovery size experiments (Chinese).

Offline dual-radio link estimates (`dual/`) arrive here in batch 2 of the layout move.
