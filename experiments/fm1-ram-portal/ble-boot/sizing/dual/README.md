# Offline mixed radio sizing only
Use a scratch folder with a writable empty parent. Never run the resulting object on a device. Needs the FM1 Rust PoC with wifi.app already built, and fm1-base including its BSP (same source as the A-E bench). From this directory

    export FM1B_TOOLCHAIN=open FM1B_OPEN_TC=/absolute/path/pi32v2-llvm/bin JIELI_TOOLCHAIN=open
    export RAM_BUILD=/absolute/path/to/patched/m-apps/build
    mkdir -p results
    python3 run.py /absolute/path/to/fm1-base B
    bash link.sh

run.py adapts the earlier A-E harness to retain the C BLE compiler outputs in ../obj. B retains BLE pairing and discovery. link.sh forces both independent entry points into one ELF for offline sizing. The Rust runtime wins duplicate memcpy, memset and memcmp names. Eight absent C startup symbols resolve to placeholder zero. This is intentionally NOT executable. No BLE-to-Rust session callbacks are attached. The raw .text and .lab_entry are measured without APP1 trailer or decompressor.

Observed 105588 raw, 60988 LZMA, 4548 below 65536 before overhead. BSS 156660, stacks 17408, DMA 3328. Both ble_wl82_rx_irq and ble_wl82_event_irq retained. No evidence of runtime fit or coexistence. Fixes needed before execution include a shared radio owner (C rf_share.h and Rust fm1_ble::rf_init otherwise both initialize), installing and restoring IRQ 29/45 vectors (Rust fm1_irq lacks this), verifying DMA and interrupt stacks, isolating persistence, and wiring asynchronous BLE frames into Session::feed. Consider choosing transport before initialization.
