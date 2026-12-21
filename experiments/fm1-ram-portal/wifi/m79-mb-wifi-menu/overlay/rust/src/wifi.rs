// SPDX-License-Identifier: MIT
//! The menu's WIFI item (FM-1 only): the flasher app, an APP1 file, from its fixed NOR slot (`wifi_slot.rs`) to the
//! app RAM, checked, and run. No transport, no directory, no retry: one pinned file or a refusal.
use crate::formats::{Flash, crc16, le16, le32};
use crate::hw::Text;
use crate::text;
use crate::wifi_slot::{PIN_LEN, PIN_SHA256, SLOTS, SLOT_SIZE};

/// Where an app is loaded and run: the same RAM as `midi_update::app_ram()` (docs/SPEC.md §11.8).
pub const APP_RAM: usize = 0x01c3_0000;
/// The LSB clock in MHz that the app is told it has.
pub const LSB_MHZ: u32 = 60;
const APP_MAGIC: u32 = 0x3150_5041; // "APP1"
const APP_BOARD: u8 = 1;
const APP_FORMAT: u8 = 1;

/// The file the build trusts.
pub struct Pin {
    pub len: u32,
    pub sha256: [u8; 32],
}

pub const PIN: Pin = Pin {
    len: PIN_LEN,
    sha256: PIN_SHA256,
};

/// Why the file was refused, nothing run.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Refusal {
    NotPinned,
    Bounds,
    Read,
    Trailer,
    Crc,
    Digest,
}

impl Refusal {
    pub fn text(self) -> Text {
        match self {
            Refusal::NotPinned => text!("WIFI NOT PINNED"),
            Refusal::Bounds => text!("WIFI BAD SLOT"),
            Refusal::Read => text!("WIFI READ ERROR"),
            Refusal::Trailer => text!("WIFI NOT AN APP"),
            Refusal::Crc => text!("WIFI BAD CRC"),
            Refusal::Digest => text!("WIFI NOT TRUSTED"),
        }
    }
}

/// The pinned file from the first candidate slot that holds it (`SLOTS`) into `ram` (at least the pinned length). When
/// none does, the refusal of the first (the fixed slot).
pub fn load(flash: &impl Flash, pin: &Pin, ram: &mut [u8]) -> Result<(), Refusal> {
    let first = load_at(flash, pin, ram, (SLOTS[0] as u32) << 12);
    if first.is_ok() {
        return first;
    }
    for &sector in &SLOTS[1..] {
        if load_at(flash, pin, ram, (sector as u32) << 12).is_ok() {
            return Ok(());
        }
    }
    first
}

/// The pinned file from one slot, checked: the bounds before any read, the trailer before the body, then the body's
/// CRC and the digest over what is in RAM. Reads nothing more than the file.
fn load_at(flash: &impl Flash, pin: &Pin, ram: &mut [u8], slot: u32) -> Result<(), Refusal> {
    let len = pin.len as usize;
    if len == 0 || pin.sha256 == [0; 32] {
        return Err(Refusal::NotPinned);
    }
    if !(16..=SLOT_SIZE as usize).contains(&len) || len > ram.len() || slot > flash.capacity() {
        return Err(Refusal::Bounds);
    }
    let end = slot + pin.len;
    if end > flash.capacity() {
        return Err(Refusal::Bounds);
    }
    let mut trailer = [0; 8];
    if !flash.read(end - 8, &mut trailer) {
        return Err(Refusal::Read);
    }
    if le32(&trailer, 0) != APP_MAGIC || trailer[6] != APP_BOARD || trailer[7] != APP_FORMAT {
        return Err(Refusal::Trailer);
    }
    let ram = &mut ram[..len];
    if !flash.read(slot, ram) {
        return Err(Refusal::Read);
    }
    let (body, tail) = ram.split_at(len - 8);
    if tail != trailer {
        return Err(Refusal::Trailer);
    }
    if crc16(0, body) != le16(&trailer, 4) {
        return Err(Refusal::Crc);
    }
    if sha256(ram) != pin.sha256 {
        return Err(Refusal::Digest);
    }
    Ok(())
}

const K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

fn compress(h: &mut [u32; 8], block: &[u8]) {
    let mut w = [0u32; 64];
    for i in 0..64 {
        w[i] = if i < 16 {
            u32::from_be_bytes([
                block[4 * i],
                block[4 * i + 1],
                block[4 * i + 2],
                block[4 * i + 3],
            ])
        } else {
            let (a, b) = (w[i - 15], w[i - 2]);
            w[i - 16]
                .wrapping_add(a.rotate_right(7) ^ a.rotate_right(18) ^ a >> 3)
                .wrapping_add(w[i - 7])
                .wrapping_add(b.rotate_right(17) ^ b.rotate_right(19) ^ b >> 10)
        };
    }
    let mut v = *h;
    for i in 0..64 {
        let [a, b, c, d, e, f, g, hh] = v;
        let t1 = hh
            .wrapping_add(e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25))
            .wrapping_add(g ^ e & (f ^ g))
            .wrapping_add(K[i])
            .wrapping_add(w[i]);
        let t2 = (a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22))
            .wrapping_add(a & b | c & (a | b));
        v = [t1.wrapping_add(t2), a, b, c, d.wrapping_add(t1), e, f, g];
    }
    for i in 0..8 {
        h[i] = h[i].wrapping_add(v[i]);
    }
}

/// FIPS 180-4 SHA-256.
pub fn sha256(data: &[u8]) -> [u8; 32] {
    let mut h = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
        0x5be0cd19,
    ];
    let mut blocks = data.chunks_exact(64);
    for block in &mut blocks {
        compress(&mut h, block);
    }
    let rest = blocks.remainder();
    let mut last = [0u8; 128];
    last[..rest.len()].copy_from_slice(rest);
    last[rest.len()] = 0x80;
    let n = if rest.len() < 56 { 64 } else { 128 };
    // (The length in bits, in 32: a file here is at most 128 KiB.)
    last[n - 4..n].copy_from_slice(&((data.len() as u32) << 3).to_be_bytes());
    for block in last[..n].chunks_exact(64) {
        compress(&mut h, block);
    }
    let mut out = [0; 32];
    for (i, word) in h.iter().enumerate() {
        out[4 * i..4 * i + 4].copy_from_slice(&word.to_be_bytes());
    }
    out
}
