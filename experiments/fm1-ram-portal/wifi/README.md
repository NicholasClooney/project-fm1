# Wi-Fi upload path

The RAM-only Wi-Fi path: a QR portal shown by the FM-1, phone upload tests and client probes. Nothing here flashes the FM-1 except the m79-flasher write build, and only in the user-confirmed device test. Safety notes and the USB steps are in the [portal README](portal/README.md). The one launcher is `phase2/launch.py`.

- [portal/](portal/README.md): the v1 QR portal (Rust HTTP and QR code, host tests, size results) with the USB/Wi-Fi steps 1-5 and safety notes.
- [m-apps/](m-apps/): patched upstream m-apps source tree. After editing it, sync `phase2/`.
- [phase2/](phase2/): Backup 02 release folder and the launcher `launch.py`. Put `recovery.app` here (gitignored).
- [phase3/](phase3/README.md): loopback browser install demo and deterministic recovery tests (see [phase03-install](../docs/development/phase03-install.md)).
- [phase35/](phase35/README.md): RAM-only phone upload with receipts up to 1 MiB (see [phase35-upload](../docs/development/phase35-upload.md) and the [M70 device test](../docs/development/m70-device-test.md)).
- [m79-flasher/](m79-flasher/README.md): the standalone Wi-Fi flasher app (dry-run default, write build limited to the firmware range). Device test: [wifi-flasher-device-test](../docs/development/wifi-flasher-device-test.md).
- [m80-size/](m80-size/README.md): size variants of the flasher (build-time patches, measured option table, no device).
- [m81-usbmidi/](m81-usbmidi/README.md): phone USB MIDI reinstall of the flasher via MB's RUN (0x25), slot picked from placements.json (host-tested).
- [cli-probe/](cli-probe/README.md): Rust UDP client and mock for the early probe.
- [upstream-probe/](upstream-probe/): upstream licence and probe copies, with their own `LICENSE`, `LICENSES/` and `NOTICE.TXT`.
- [m79-mb-wifi-menu/](m79-mb-wifi-menu/README.md): m-bootloader v3.1 plus the WIFI menu item that runs the flasher app from a fixed NOR slot (patch, overlay and build script; tested offline only).
- [m83-fm1base-entry/](m83-fm1base-entry/README.md): receiver core, host test and variant build script that size a wireless-update entry in fm1-base firmware (sizing only, no device).
