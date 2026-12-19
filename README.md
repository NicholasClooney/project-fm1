# project-fm1

Music and firmware experiments for the M-VAVE FM1 pocket FM synthesizer: generative music played over Bluetooth MIDI, and custom firmware that runs on the FM1 itself.

This is a hobby project, not made or supported by M-VAVE. Nothing here is a finished product.

## What is in it

| Folder | What | Status |
|---|---|---|
| [experiments/stone-age-fm](experiments/stone-age-fm/README.md) | Generative Stone Age style game music: a grammar driven composer, an ambient engine and an offline DX7 style renderer | Prototype, works on a Mac with an FM1 |
| [lib/fm1-core](lib/fm1-core/README.md) | Shared code: the FM1 BLE MIDI driver (`fm1`) and the offline DX7 emulator (`emu`) | Used by the experiments |
| [firmware/tidepool](firmware/README.md) | [Tidepool](https://github.com/pjh-133/tidepool-fm1), an ambient loop instrument that replaces the FM1's firmware, with Bluetooth audio output added | Experimental, see the limits below |

More experiments get their own folder under [experiments/](experiments/README.md).

The repository contains no game audio or game assets. The StoneAge profiles in stone-age-fm are aggregate statistics only.

## Try it

Install [uv](https://docs.astral.sh/uv/). For the music experiments, connect the FM1 over Bluetooth MIDI in macOS Audio MIDI Setup, then run an experiment from its own folder:

```sh
cd experiments/stone-age-fm
uv run engine.py --dry-run --seed 7
```

The driver's commands and safety limits are in [lib/fm1-core](lib/fm1-core/README.md).

For Tidepool, clone with submodules, because the firmware builds on [fm1-base](https://github.com/charlesvestal/fm1-base):

```sh
git clone --recursive <this repo>
scripts/tidepool-build.sh test      # host simulator and its test scripts
scripts/tidepool-build.sh bundle    # browser emulator as one HTML page (needs Emscripten)
```

The build needs Python with Pillow, and Emscripten for the browser emulator. [Tidepool import](docs/development/tidepool-import.md) has the details, the pinned versions and how the toolchains were checked.

## Tidepool and its upstream

`firmware/tidepool` is a squashed copy of upstream [pjh-133/tidepool-fm1](https://github.com/pjh-133/tidepool-fm1), imported as one commit, with our changes as separate commits on top:

1. **Bluetooth audio**: A2DP output to speakers and headphones from the FX button, on a newer fm1-base. Kept self-contained so it can go upstream on its own.
2. **Autosave**: remembers each scene's loops and saves after an edit, with a HOME config screen.
3. **Browser emulator and bundle**: demo Bluetooth devices in the emulator and a one-file offline page.

Only the Bluetooth change is meant for upstream. The fork [NicholasClooney/fork-tidepool-fm1](https://github.com/NicholasClooney/fork-tidepool-fm1) is where that pull request will come from. Nothing has been pushed or proposed yet. Scripts in `scripts/` update from upstream and export commits back out; see the [import doc](docs/development/tidepool-import.md).

## Honest status

- **Autosave does not work yet.** It passes the host simulator tests but does not seem to save on real hardware. It has not been investigated. Use the SAVE button.
- **Bluetooth audio** has been tested in the host simulator here, with a stand-in radio. The browser emulator builds but was not opened. The only hardware test is the author's own offline build, which this repo cannot reproduce.
- **The device firmware build was not verified here**: the JieLi toolchain and SDK were not installed. Nothing in this repo flashes an FM1.
- Installing custom firmware replaces the FM1's own firmware. It can lose recordings or leave the device unable to start. Read [Tidepool's own warnings](firmware/tidepool/README.md) first and keep a way back to the stock firmware.

## Contributing

Ideas and fixes are welcome. Start with the [docs](docs/README.md); [AGENTS.md](AGENTS.md) lists the conventions for commits and branches.

## License

The repository is under the [MIT License](LICENSE). `firmware/tidepool` keeps its own licenses: Tidepool is under MPL 2.0, and fm1-base and felucca-bsp carry theirs.
