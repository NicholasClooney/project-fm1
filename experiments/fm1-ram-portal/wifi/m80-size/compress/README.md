# M80 · compressing the flasher (worker B)

Self-extracting wrapper for the M79 flasher: the whole app image packed with Upkr, behind a 372 B stub, as an ordinary RAM app that MB loads and pins unchanged. Measured numbers and the options judged: [results.md](results.md). Never run on a device.

Run from `experiments/fm1-ram-portal/`. `TOOLCHAIN` and `PI32V2_RUST` as in the [m79 README](../../m79-flasher/README.md); the encoder is Upkr at the commit MB's CI uses:

```sh
cargo install --locked --git https://github.com/exoticorn/upkr --rev a9e56d9d50d1f64cab7590f2c584a12b173e7715 --root scratch/m80/official upkr
python3 -B wifi/m80-size/build_variant.py [--opt a,b] [--write]        # worker A's builder: scratch/m80/<name>/wifi.app
python3 -B wifi/m80-size/compress/pack.py scratch/m80/default-dry/wifi.app --out scratch/m80/sfx/default-dry   # -> sfx.app
python3 -B wifi/m80-size/compress/matrix.py                             # pack every scratch/m80/*/wifi.app, print the table
python3 -B wifi/m80-size/compress/check.py                              # offline checks (add TOOLCHAIN for the link check)
python3 -B wifi/m80-size/compress/measure.py APP.app                    # Upkr, LZMA, zlib sizes, with and without the call filter
python3 -B wifi/m80-size/compress/parts.py APP.app wifi.map             # data parts packed alone
```

| Path | What |
|---|---|
| `pack.py` | app in, self-extracting app out. Checks the input trailer, unpacks the stream with the same C source on the host and with `upkr -d`, models the file layout against the linker symbols, and writes `sfx.app` plus the ELF and map |
| `sfx/` | the stub: `sfx.c` (stage A copy), `jump.S` (stage B frame and the jump), `unpack.c` (Upkr, `-p 2`), `pack.S`, `sfx.ld` |
| `matrix.py`, `measure.py`, `parts.py`, `check.py` | measuring and checks |

## How the stub works

MB loads the file at `0x01C30000` and calls its first byte (SPEC 11.8). Stage A (38 B) copies stage B and the pack up to `0x01C60000`. Stage B unpacks the original image over `0x01C30000` and jumps to its first byte with `r0` and `r1` as MB gave them, with nothing of its own left on the stack, so the app returns to MB's caller as before. The pack lives in what is the app's `.bss`, which `app_start` clears afterwards. The unpacked image is the unchanged app payload byte for byte (the 8-byte trailer is not packed; the wrapper has its own).

- No bounds checks in the unpacker: MB pins the whole file (SHA-256, CRC-16) before it runs, so a bad stream cannot reach it. Do not reuse it for unpinned input.
- A different file is a different pin: `PIN_LEN` and `PIN_SHA256` in the MB build change (see the [WIFI menu README](../../m79-mb-wifi-menu/README.md)); nothing else in MB does.
- Outputs go to `scratch/m80/` (gitignored). Never commit them.
