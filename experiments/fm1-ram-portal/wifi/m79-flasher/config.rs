// SPDX-License-Identifier: MIT
//! The Wi-Fi config record in the flasher slot's last sector, for an app that MB loads from flash
//! (MB pins the app's bytes, so nothing can be patched into them per device).
//!
//! The record sits at `AT` = 0xD8000, inside the slot `[0xB9000, 0xD9000)` but after the pinned
//! app length, so the pin does not cover it. The slot stays forbidden for writes (guard.rs); a
//! host tool puts the record there with the slot image. 113 bytes, the rest of the sector 0xFF:
//!
//! | at | len | |
//! |---|---|---|
//! | 0 | 8 | magic `FM1WCFG1` |
//! | 8 | 1 | version, 1 |
//! | 9 | 1 | SSID length, 1..=32 |
//! | 10 | 1 | password length, 0 (open) or 8..=63 |
//! | 11 | 1 | reserved, 0 |
//! | 12 | 33 | SSID, printable ASCII, NUL padded |
//! | 45 | 64 | password, printable ASCII, NUL padded |
//! | 109 | 4 | CRC-32 (zlib) of bytes 0..109, little endian |

pub const AT: u32 = 0xD8000;
pub const LEN: usize = 113;
const MAGIC: &[u8; 8] = b"FM1WCFG1";

pub fn crc32(data: &[u8]) -> u32 {
    let mut crc = !0u32;
    for &b in data {
        crc ^= b as u32;
        for _ in 0..8 {
            crc = (crc >> 1) ^ if crc & 1 != 0 { 0xedb8_8320 } else { 0 };
        }
    }
    !crc
}

fn text(field: &[u8], len: usize) -> bool {
    field[..len].iter().all(|b| (32..127).contains(b)) && field[len..].iter().all(|&b| b == 0)
}

/// `(ssid, password)` in the shapes the app's `load_config` fills, or `None` for any defect.
pub fn parse(raw: &[u8; LEN]) -> Option<([u8; 33], [u8; 64])> {
    if &raw[..8] != MAGIC || raw[8] != 1 || raw[11] != 0 {
        return None;
    }
    if crc32(&raw[..109]) != u32::from_le_bytes([raw[109], raw[110], raw[111], raw[112]]) {
        return None;
    }
    let (s, p) = (raw[9] as usize, raw[10] as usize);
    if !(1..=32).contains(&s) || !(p == 0 || (8..=63).contains(&p)) {
        return None;
    }
    if !text(&raw[12..45], s) || !text(&raw[45..109], p) {
        return None;
    }
    let mut name = [0u8; 33];
    let mut pass = [0u8; 64];
    name.copy_from_slice(&raw[12..45]);
    pass.copy_from_slice(&raw[45..109]);
    Some((name, pass))
}
