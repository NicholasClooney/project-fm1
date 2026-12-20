# Firmware

Custom firmware for the M-VAVE FM1, one folder each. See [Tidepool firmware import](../docs/development/tidepool-import.md) for how a folder is imported, updated and exported.

- [tidepool](tidepool/README.md): the Tidepool ambient loop instrument, a squashed subtree of upstream `pjh-133/tidepool-fm1` with our changes on top (Bluetooth audio, autosave with a 1-60 s delay, a GLO-hold sleep timer, an EDIT-hold panel lock, browser emulator).

## Autosave status

Autosave (per-scene loop persistence, a debounced save two seconds after the last edit, the HOME config screen with its toggle) works on a real FM1, confirmed by the user.
