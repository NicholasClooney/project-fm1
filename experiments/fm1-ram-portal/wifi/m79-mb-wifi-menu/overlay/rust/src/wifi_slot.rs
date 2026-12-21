// SPDX-License-Identifier: MIT
//! Where the Wi-Fi flasher app (an APP1 file) sits in the FM-1's NOR, and which exact file the bootloader trusts.
//! The one place these numbers are written: `wifi.rs` reads them, and `tools/wifi_slot.py` (which parses this file)
//! gives them to the installer, the pin tool and the tests. Change them here only.
//!
//! The slot is not a container: no header, directory or pointer. It is the raw APP1 file at a fixed offset. Its own
//! 8-byte trailer ends it (`"APP1"`, CRC-16/XMODEM of everything before the trailer as u16 LE, board 1, format 1:
//! the format of `midi_update`'s RUN, docs/SPEC.md §11.8). Length and SHA-256 come from the pin below, which the
//! build holds: a different app is a different pin, so a new bootloader build.

/// The NOR offset of the file's first byte: sector aligned, in the 32 sectors `[0xB9000, 0xD9000)` (after the
/// config, before the panel data at 0xDC000).
pub const SLOT: u32 = 0x000b_9000;
/// Where else the flasher may sit (M81): after flashing a firmware, the flasher rewrites itself into the slot that
/// firmware's placement gives (`wifi/m81-placement`), so the menu looks at each candidate, as the sector index
/// `address >> 12` (one byte each: 0xB9 is the fixed slot above). The pin decides: the first candidate whose file
/// passes the trailer, the CRC and the SHA-256 is the one run; a stale copy at another candidate is never run.
/// The unpacked flasher sits at 0xBD000, the packed one at 0xCC000 or 0xCE000 (placements.json).
pub const SLOTS: [u8; 4] = [0xb9, 0xbd, 0xcc, 0xce];
/// The slot's size, which no pinned length may pass: 128 KiB.
pub const SLOT_SIZE: u32 = 0x2_0000;

/// The pinned file's length in bytes, trailer included. 0 means no app is pinned: the menu item refuses.
pub const PIN_LEN: u32 = 0;
/// The pinned file's SHA-256, over all `PIN_LEN` bytes. `tools/wifi_slot.py pin <app.bin>` writes both.
pub const PIN_SHA256: [u8; 32] = [
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
];
