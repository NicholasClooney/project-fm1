# MvaveFM1Unbricker audit

Researched 2026-12-18. Status: concluded (source read only; nothing was run, no device touched).

**Summary:** Is MvaveFM1Unbricker safe to run `backup` on our FM1? Yes, with changes to how we run it, none to its code. At commit `331f848c96842bd7e3d4ab4bcdc05604fe64f9a2` (v1.4.0) the `find`, `softkey` and `backup` paths send no flash erase or write: the only flash command is read (`0xFD05`). The writing commands are separate subcommands, each behind its own gate. Two things to handle: `setup` installs unpinned packages, so we pin them ourselves, and `sudo` runs code from user-writable folders. Verdict: **safe with changes**. Runbook in section 4.

**Question:** Before we run its `backup` on the user's M-VAVE FM1 (macOS, Apple silicon), does the tool do only what it says, and how do we run it with the least risk? Follows [fm1-firmware-backup.md](fm1-firmware-backup.md).

**Constraints:** read-only audit. We did not run the tool or its setup, touch the device, or use sudo. Repo cloned into the scratchpad (`unbricker-src`) and pinned to the commit above; `jl-uboot-tool` cloned the same way at its pinned commit `adb3f18889e88ac512ce0a3c4d8cc3d3cb30696a` for reading (`jlub-src`).

**Assumptions:**

- The code on GitHub at the pinned commit is what the user will run. Always clone and `git checkout` that hash, never the ZIP link on its web page (`archive/refs/heads/main.zip` moves).
- The `wl82loader.bin` blob (RAM program uploaded to the chip) is not auditable: it is binary. We rely on its pinned sha256 and on `jl-uboot-tool` being the community's reference tool.
- PyPI package contents are what their maintainers published. Not checked.

## Findings

### 1. Language, dependencies, install, macOS, sudo

- Python 3.9+, standard library only for the tool itself (`fm1_unbrick.py` 2568 lines, `fm1_macusb.py` 329 lines). One author (Michael P Jones, 23 commits), MIT licence.
- Third-party code: `jl-uboot-tool` (kagaimiq), fetched by `setup` with `git clone` then `git checkout` of a hardcoded commit, then `verify_jlub` re-checks the commit and the loader's sha256 (`d41da612...5376`). I cloned that commit and the loader hash matches.
- Dependencies are **not pinned**. `setup` runs `pip install -r jl-uboot-tool/requirements.txt` (`crcmod pyyaml pycryptodomex tqdm`), `pip install pyusb libusb-package` (macOS) and `pip install python-rtmidi`, all with `sys.executable -m pip` (so into the venv, if we use one). Latest on PyPI today: crcmod 1.7 (source only, compiles a C extension, needs Xcode CLT), pyyaml 6.0.5, pycryptodomex 3.24.2, tqdm 4.70.2, pyusb 1.3.1, libusb-package 1.0.30.1 (bundles libusb, arm64 wheel), python-rtmidi 1.5.8.
- macOS: supported since 1.4.0. macOS has no SCSI pass-through, so `fm1_macusb.py` speaks USB Bulk-Only Transport itself through libusb. README says tested on Apple silicon, 2026-11-10 (`info`, `backup`, `restore`, `full-restore`): the author's claim, not verified by us.
- sudo, exactly why: `connect()` calls `check_privileges`, which on macOS requires `euid == 0` for any command that opens the device (`info`, `backup`, `restore`...). The reason is `BotScsiDev.open`: `detach_kernel_driver` takes the FM1 away from macOS's disk driver, which libusb can only do as root. **No sudo** for `softkey` (CoreMIDI) and `find` (reading USB descriptors). `setup` needs no sudo.
- Side effects of sudo: output files and `__pycache__` become root-owned, and root executes Python from folders the user can write (the venv, `jl-uboot-tool/`, the clone). Acceptable on a single-user Mac if the clone is ours and pinned; use `python -B` and `chown` afterwards.

### 2. Everything sent to the device

**`softkey`** (MIDI, via python-rtmidi, no sudo):

| Bytes | Meaning | When |
|---|---|---|
| `F0 00 32 45 00 00 00 40 7F F7` | `HS_QUERY`. Unpacks (7-bit) to `00 59 11 00 00 00 FF`: the update protocol's `0x11` identity handshake. The device answers `FM-1_0xx`. | Up to 3 tries, 1 s each, before the key |
| `F0 22 24 35 7D F7` | soft key: enter ROM download mode, writes nothing | After you type `UBOOT` (or `--yes`); sent 3 times, 20 ms apart |

- Not sent: `F0 22 24 35 7F F7` (M-UPGRADE start), `0x21`, `0x24`-`0x26`, `7E`. Grepped: the only `F0 22 24 35` constant is `SOFT_KEY`.
- Guards before the key: exactly one MIDI port with `fm-1` in its name (else refuses, which also covers BLE plus USB both showing); the identity must match `FM-1_\d+`; an `ota-` identity (unit mid-update) is refused; no answer is refused unless `--i-know`. It then polls USB for the `WL82 UBOOT1.00` disk for 15 s.
- Caveat: our earlier doc said not to run the `0x11` handshake just to check the version. `softkey` sends it three times at most. The RE notes treat `0x11` as identity only (the session starts with `7F`), and the author tested on stock V15, so I rate it low risk, but it is a stock-firmware code path we have not seen run.

**`find`** (USB, no sudo): reads descriptors only (`usb.core.find` for `4C4A:8057`). No transfer to the device. Without `--device`, refuses zero or several candidates.

**`backup DIR`** (USB SCSI Bulk-Only, sudo). Sequence in `connect()` then `take_backup()`:

| # | SCSI | What | Writes? |
|---|---|---|---|
| 1 | `INQUIRY 0x12` | vendor must be `WL82`, else `SafetyError`, device untouched | no |
| 2 | `0xFD07` `mem_read` 512 B at `0x1C7C000` | "retained RAM" diagnostic from the ROM, failure ignored | no |
| 3 | `0xFB06` `mem_write` x N, 512 B each | uploads `wl82loader.bin` to **RAM** at `0x1C02000` (sha256 checked twice) | RAM only |
| 4 | `0xFB08` `mem_jump` to `0x1C02000` | runs that loader | starts code |
| 5 | `0xFC14` usb buffer size, `0xFC09` chip key, `0xFC0A` online device | identity: needs chip key `0x980F` and flash id `0x856014` or `0xB36014`, else `SafetyError` before any read | no |
| 6 | `0xFD05` `flash_read` x 2048, twice | whole 1 MiB, 512 B per read (`io_max`) | no |
| - | `TEST UNIT READY 0x00` every idle second | keepalive thread; the WL82 resets itself after ~10 s idle | no |
| - | `REQUEST SENSE 0x03`, BOT class reset `0x21 0xFF` | only after an error | no |

- Flash writes cannot be reached from these paths. `flash_erase_*` and `flash_write` are called only in `erase_range`/`write_range` (via `write_and_verify`, used by `restore`), `repair_sectors` and `full_sectors`. Their callers are `cmd_restore`, `cmd_repair_settings` and `cmd_full_restore`. `cmd_backup` calls `check_identity` and `take_backup`, and `take_backup` calls `read_flash` and file writes only. `run_app`, `write_chipkey`, `flash_erase_chip` and `set_flash_cmds` are never called. `cmd_info` is `check_identity` only.
- No default args or fallbacks lead to a write. `read_flash` has no retry: a short read raises. If the two reads differ it raises `UnbrickError` and saves nothing. `--i-know` only relaxes the chip key and flash id check and the device selection, so never pass it. `--dry-run` swaps in an in-memory mock (no real device).
- What is unavoidable: step 3-4 run a closed binary on the chip's RAM. A reset or power-cycle removes it. It is the same loader jl-uboot-tool uses for every JieLi chip.
- `backup` output: `DIR/fm1-recovery-<timestamp>/` with `full-flash-before.bin` (written with `xb`, so no overwrite, fsync, read back and compared), `backup.json` (sha256s), `retained-ram.bin`, `unbrick.log`. Also `./logs/unbrick-<timestamp>.log` in the current directory. `info` would additionally write `retained-ram.bin` into `./backups/` (not needed, skip it: `backup` runs the same identity check first).

### 3. Anything suspicious

Nothing found.

- Network: `setup` only (GitHub clone, or a ZIP download if git is missing, from the pinned-commit URL; plus pip). No network code in `find`, `info`, `softkey`, `backup`. `docs/app.js` and `docs/index.html` (the project's web page) have no fetch, XHR, beacons or analytics, only links.
- No `curl | sh`, `eval`, `exec`, `pickle`, `base64` or dynamic imports in the tool or in the jl-uboot-tool Python at the pinned commit (greps matched only `cmd_exec` and a Windows-only `ctypes`). No telemetry. No `expanduser`, no home-directory access.
- Writes outside its folder: only the paths we pass (`DIR`, `--log-dir`, `--jl-dir`; defaults are relative to the current directory and the script folder). `.gitignore` already lists `backups/ logs/ jl-uboot-tool/ .venv/ *.bin`.
- Its own `git` and `pip` subprocesses are the only subprocesses. `setup` also runs `git -C` inside its own folder.
- The Defender false positive in its history (commit `7e33aea`, `docs/app.js`) is about the web page's JavaScript, not the CLI.
- The residual trust items are the unpinned PyPI packages and the opaque loader blob, covered below.

### 4. Runbook (at the pinned commit, isolated venv, output outside git)

Run each block yourself in a Terminal outside `project-fm1`. Do not use `setup`'s pip steps: install pinned versions ourselves.

```sh
# 0. fetch at the pinned commit (no code runs)
mkdir -p ~/Source/Tools && cd ~/Source/Tools
git clone https://github.com/Quixotic7/MvaveFM1Unbricker && cd MvaveFM1Unbricker
git checkout 331f848c96842bd7e3d4ab4bcdc05604fe64f9a2
git clone https://github.com/kagaimiq/jl-uboot-tool
cd jl-uboot-tool && git checkout adb3f18889e88ac512ce0a3c4d8cc3d3cb30696a && cd ..   # the commit setup would use
shasum -a 256 jl-uboot-tool/data/loaderblobs/usb/wl82loader.bin   # must start d41da612
```

```sh
# 1. venv with pinned packages (python-rtmidi only for softkey)
python3 -m venv .venv
.venv/bin/python -m pip install crcmod==1.7 pyyaml==6.0.5 pycryptodomex==3.24.2 tqdm==4.70.2 \
    pyusb==1.3.1 libusb-package==1.0.30.1 python-rtmidi==1.5.8
.venv/bin/python -m pip freeze > ~/FM1-pip-freeze.txt   # keep for the record
# crcmod 1.7 is source-only: needs Xcode command line tools. If pip cannot find a wheel for your Python version
# for another package, use an older python3 (3.11 to 3.13) rather than relaxing the pins.
```

(`setup --no-pip` would also work: it re-verifies the jl-uboot-tool commit and loader hash. Running it is optional.)

```sh
# 2. user: FM1 on its normal screen, USB-C straight to the Mac (data cable, no hub),
#    BLE unpaired or Bluetooth off, M-VAVE app / DAWs / browser MIDI pages closed.
mkdir -p ~/FM1-backups
.venv/bin/python -B fm1_unbrick.py softkey --dry-run --log-dir ~/FM1-backups/logs   # optional rehearsal, mock device only
sudo -v && .venv/bin/python -B fm1_unbrick.py softkey --log-dir ~/FM1-backups/logs && sudo .venv/bin/python -B fm1_unbrick.py backup ~/FM1-backups --log-dir ~/FM1-backups/logs
```

- `--log-dir` and `--dry-run` belong to each subcommand's parser, so they go **after** the subcommand (checked in `build_parser`).
- `sudo -v` first so the password prompt does not eat the ~30 s ROM window. At the `UBOOT` prompt, type `UBOOT`. The `&&` starts `backup` as soon as `softkey` saw the disk.
- Do not run `info`, `find` with sudo, `restore`, `full-restore`, `repair-settings`, `extract`, or any `--i-know`, `--force-write`, `--yes` on a write command.
- Dismiss macOS's "disk not readable" dialog with **Ignore**, never Initialize or Eject.
- Expected output: `Chip key 0x980F`, `Flash ID 0x856014` (or `0xB36014`), two `Backup read` progress lines, `read 1 sha256 X`, `read 2 sha256 X` (same), `Backup OK`, `(both reads identical)`, exit code 0. Then `Everything from this run is in one folder`.

```sh
# 3. verify and secure (no sudo needed for reading once chowned)
sudo chown -R "$USER" ~/FM1-backups
cd ~/FM1-backups/fm1-recovery-*/
stat -f %z full-flash-before.bin                 # must print 1048576
shasum -a 256 full-flash-before.bin              # must equal backup_sha256 in backup.json and both "read N sha256" lines in unbrick.log
grep -E "sha256|Backup OK|identical" unbrick.log
chmod 400 full-flash-before.bin
cp -p full-flash-before.bin <second location, e.g. an encrypted disk>   # holds private data: never into git
```

Fail conditions: the two reads differ (cable or hub: stop, change cable, retry); size not 1048576; hash mismatch; a `SafetyError` about chip key or flash id (do not override: report it). `analyse_dump` also prints the boot head and firmware sha256 and says `official M-VAVE V15 (exact)` if it matches, which would confirm the V15 guess.

**By hand (user):** USB-C data cable direct to the Mac; close MIDI apps; unpair BLE; type the `sudo` password at `sudo -v`; type `UBOOT`; click Ignore on the disk dialog; after the backup, **unplug, power the FM1 off, wait 5 s, power on**, and confirm it boots normally and its version. If the soft key gets no `WL82 UBOOT1.00` disk within 15 s the unit just stays on its normal firmware or in ROM mode: power-cycle it, and do not retry more than once without reading the log. If the screen stays dark after a failed run, power-cycle; the ROM mode never writes, so the unit returns to stock.

## Conclusion

**Verdict: safe with changes.** Confidence: medium-high that `softkey`, `backup` and `find` are read-only on the device, from reading every path, the `grep` of all flash-mutating calls and the gate code. Changes: pin the pip packages (not `setup`'s unpinned installs), run `-B` from our own clone at the pinned commit, `--log-dir` and `DIR` outside git, `chown` after sudo, never use `--i-know` or write commands.

Still unknown or only trusted:

1. The loader blob and the stock firmware's behaviour on `0x11` are unverified by us. The tool's author reports the same flow working on stock V15 on Apple silicon.
2. Our unit's flash id and chip key: the tool checks them before reading and stops otherwise.
3. ROM mode on macOS lasts ~30 s unless the tool opens the device; a miss means a power-cycle and one more try, not damage.
4. The tool's own tests (`tests/`, 2300 lines against a mock) were not run.
5. Mistakes in this runbook's ordering are caught by the tool itself: `backup` refuses without sudo and `softkey` refuses without a single FM-1 MIDI port.

**Outcome:** Nothing yet. Next: main decides whether the user runs the runbook; then record the backup's sha256 (not the file) and the decision in `docs/decisions/`.
