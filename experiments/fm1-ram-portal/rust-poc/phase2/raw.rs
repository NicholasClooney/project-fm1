// SPDX-License-Identifier: MIT
//! FM-1 RAM portal, after Radio::start initialized SPI0 in single-bit mode.
//! Serial, interrupt-free m-apps loop only. No XIP reads or reinitialization.
//! Never serve the output if read() returns false.
use kit::{Aligned, Global, platform};

pub const SIZE: u32 = 1 << 20;
const BLOCK: usize = 512;
// SPI0 owns only this static, aligned destination during a synchronous read.
// A failed DMA may have timed out: never reuse the destination on that run.
static SCRATCH: Global<Aligned<BLOCK>> = Global::new(Aligned([0; BLOCK]));
static STOP: Global<bool> = Global::new(false);

/// Supported JEDEC ID or 0. Must be called after Wi-Fi join.
pub fn chip() -> u32 {
    if STOP.read() || platform::hal_fault() || platform::flash_capacity() != SIZE
        || platform::flash_read_width() != 1 {
        return 0;
    }
    let id = platform::flash_jedec();
    if matches!(id, 0x856014 | 0xb36014) && id == platform::flash_jedec()
        && !platform::hal_fault() {
        id
    } else {
        0
    }
}

/// Reads physical, unmodified NOR bytes using mboot SPI0 opcode 03.
/// Pass small buffers in the network loop to keep up with the radio.
pub fn read(offset: u32, out: &mut [u8]) -> bool {
    if offset > SIZE || out.len() > (SIZE - offset) as usize || chip() == 0 {
        return false;
    }
    // Safety: the RAM app calls serially with interrupts disabled, never from
    // a callback inside SPI0; no other code can reach this scratch buffer.
    let scratch = unsafe { &mut SCRATCH.get().0 };
    let mut address = offset;
    for dst in out.chunks_mut(BLOCK) {
        let buf = &mut scratch[..dst.len()];
        // platform::read uses the raw pass-through DMA path and waits for CS
        // release before returning. Read a second time to catch transient faults.
        if !platform::read(address, buf) {
            STOP.set(true);
            return false;
        }
        dst.copy_from_slice(buf);
        // Poison each byte so a short or stale second DMA cannot match.
        for b in buf.iter_mut() { *b = !*b; }
        if !platform::read(address, buf) || dst != buf {
            STOP.set(true);
            return false;
        }
        address += dst.len() as u32;
    }
    true
}
