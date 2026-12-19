# Firmware

Custom firmware for the M-VAVE FM1, one folder each. See [Tidepool firmware import](../docs/development/tidepool-import.md) for how a folder is imported, updated and exported.

- [tidepool](tidepool/README.md): the Tidepool ambient loop instrument, a squashed subtree of upstream `pjh-133/tidepool-fm1` with our changes on top (Bluetooth audio, autosave, browser emulator).

## Autosave status

**Known not working.** Autosave (per-scene loop persistence, a debounced save two seconds after the last edit, the HOME config screen with its toggle) passes the host simulator tests, but in use on real hardware it does not seem to save yet. It has not been investigated. Use the SAVE button until it is. Do not rely on a power cycle keeping a mix.
