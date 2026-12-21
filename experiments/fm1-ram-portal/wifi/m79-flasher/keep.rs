// SPDX-License-Identifier: MIT
//! Self-preserve ("keep"): after the flasher has written a firmware, it writes its own file to
//! the slot the placement table gives for that firmware, so M-Bootloader (MB) finds it again.
//! The same write answers a USB MIDI reinstall request (part C, `FM1-REINSTALL-V1`).
//! Pure logic, no_std. The device parts (RAM image, linker symbols) are in `keep_env`.
//!
//! The file written is the one MB loaded: the app's RAM bytes from `0x01C30000` (its body; the
//! 8-byte trailer is zeroed by the app's own `.bss` clear, so it is rebuilt), with the few
//! `.data` statics the running app has changed put back to their start values and the
//! reinstall record zeroed, so the pin (SHA-256) of the slot still matches. The proof of the
//! copy is the seal: `keep_seal.py` sets a 4-byte word in the file so that the CRC-32 of the
//! whole clean body is `SEAL`. The restored image must satisfy it before anything is written.
//!
//! Slot layout: `[slot, slot + sectors * 4096)`. The file starts at `slot`. The Wi-Fi config
//! record (113 B) is the last 128 B of the extent, so the file must end 128 B before it.
use crate::config;
use crate::guard::{PAGE, SECTOR};
use crate::install::Media;

/// The CRC-32 (zlib) every clean, sealed body has. `FM1K`.
pub const SEAL: u32 = 0x4b31_4d46;
pub const TAG: [u8; 16] = *b"FM1-REINSTALL-V1";
/// Tag plus record.
pub const REQUEST_LEN: usize = 32;
/// The Wi-Fi config record sits this far from the end of the extent.
pub const CONFIG_FROM_END: u32 = 128;

/// One placement: a package SHA-256 and the slot for the flasher after it.
#[derive(Clone, Copy)]
pub struct Entry {
    pub sha: [u8; 32],
    pub slot: u32,
}

/// What the request asks: write this build's file to `slot`.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Request {
    pub slot: u32,
    pub sectors: u32,
    pub variant: u8,
}

/// The request record of part C, or `None` for all zero, a missing tag, a bad CRC or stray bytes.
pub fn parse_request(raw: &[u8; REQUEST_LEN]) -> Option<Request> {
    if raw[..16] != TAG || raw[16..].iter().all(|&b| b == 0) {
        return None;
    }
    let r = &raw[16..];
    let crc = u32::from_le_bytes([r[8], r[9], r[10], r[11]]);
    if r[6] != 0 || r[7] != 0 || r[12..16].iter().any(|&b| b != 0) || config::crc32(&raw[..24]) != crc {
        return None;
    }
    Some(Request {
        slot: u32::from_le_bytes([r[0], r[1], r[2], r[3]]),
        sectors: r[4] as u32,
        variant: r[5],
    })
}

/// CRC-16/XMODEM (the APP1 trailer's).
pub fn crc16(mut crc: u16, data: &[u8]) -> u16 {
    for &b in data {
        crc ^= (b as u16) << 8;
        for _ in 0..8 {
            crc = if crc & 0x8000 != 0 { (crc << 1) ^ 0x1021 } else { crc << 1 };
        }
    }
    crc
}

// ---- SHA-256 (FIPS 180-4), streaming, as in the MB's wifi.rs ----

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
            u32::from_be_bytes([block[4 * i], block[4 * i + 1], block[4 * i + 2], block[4 * i + 3]])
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

pub struct Sha256 {
    h: [u32; 8],
    block: [u8; 64],
    fill: usize,
    total: u64,
}

impl Sha256 {
    pub const fn new() -> Self {
        Self {
            h: [
                0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab,
                0x5be0cd19,
            ],
            block: [0; 64],
            fill: 0,
            total: 0,
        }
    }

    pub fn update(&mut self, mut data: &[u8]) {
        self.total += data.len() as u64;
        if self.fill != 0 {
            let n = (64 - self.fill).min(data.len());
            self.block[self.fill..self.fill + n].copy_from_slice(&data[..n]);
            self.fill += n;
            data = &data[n..];
            if self.fill < 64 {
                return;
            }
            compress(&mut self.h, &self.block);
            self.fill = 0;
        }
        let mut blocks = data.chunks_exact(64);
        for b in &mut blocks {
            compress(&mut self.h, b);
        }
        let rest = blocks.remainder();
        self.block[..rest.len()].copy_from_slice(rest);
        self.fill = rest.len();
    }

    pub fn finish(mut self) -> [u8; 32] {
        let bits = self.total << 3;
        let mut last = [0u8; 128];
        last[..self.fill].copy_from_slice(&self.block[..self.fill]);
        last[self.fill] = 0x80;
        let n = if self.fill < 56 { 64 } else { 128 };
        last[n - 8..n].copy_from_slice(&bits.to_be_bytes());
        for b in last[..n].chunks_exact(64) {
            compress(&mut self.h, b);
        }
        let mut out = [0; 32];
        for (i, w) in self.h.iter().enumerate() {
            out[4 * i..4 * i + 4].copy_from_slice(&w.to_be_bytes());
        }
        out
    }
}

// ---- the file to write ----

/// The flasher's own file (an APP1 file: body plus 8-byte trailer `APP1`, CRC-16 LE, board 1, format 1).
pub trait Source {
    /// Body length in bytes: the file without its 8-byte trailer.
    fn len(&self) -> usize;
    /// File bytes `[off, off + out.len())`. `clean` zeroes the reinstall record (what the slot's
    /// file holds); otherwise the bytes are as running, except the statics put back.
    fn fill(&self, off: usize, out: &mut [u8], clean: bool);
}

/// The running image in RAM. `fixes` put changed `.data` statics back to their start values;
/// `request` is the offset of the `FM1-REINSTALL-V1` tag.
pub struct RamImage<'a, const N: usize> {
    pub mem: &'a [u8],
    pub fixes: [(usize, &'a [u8]); N],
    pub request: usize,
}

fn lay(out: &mut [u8], off: usize, at: usize, src: &[u8]) {
    for (i, &b) in src.iter().enumerate() {
        let p = at + i;
        if p >= off && p - off < out.len() {
            out[p - off] = b;
        }
    }
}

impl<const N: usize> Source for RamImage<'_, N> {
    fn len(&self) -> usize {
        self.mem.len()
    }
    fn fill(&self, off: usize, out: &mut [u8], clean: bool) {
        out.copy_from_slice(&self.mem[off..off + out.len()]);
        for &(at, init) in &self.fixes {
            lay(out, off, at, init);
        }
        if clean {
            lay(out, off, self.request + 16, &[0; 16]);
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Why {
    /// The RAM image is not a clean copy of an APP1 file (trailer or CRC-16 wrong).
    Image,
    /// The slot is not the right size for this file, or outside the extent's rules.
    Slot,
    Erase,
    Program,
    /// Read-back differs from what was written.
    Verify,
}

fn crc32_run(mut crc: u32, data: &[u8]) -> u32 {
    for &b in data {
        crc ^= b as u32;
        for _ in 0..8 {
            crc = (crc >> 1) ^ if crc & 1 != 0 { 0xedb8_8320 } else { 0 };
        }
    }
    crc
}

/// The clean body's CRC-16 (for the trailer) and CRC-32 (the seal), in one pass.
fn clean_crcs(src: &impl Source) -> (u16, u32) {
    let (mut c16, mut c32) = (0, !0u32);
    let mut buf = [0u8; 64];
    let mut at = 0;
    while at < src.len() {
        let n = (src.len() - at).min(buf.len());
        src.fill(at, &mut buf[..n], true);
        c16 = crc16(c16, &buf[..n]);
        c32 = crc32_run(c32, &buf[..n]);
        at += n;
    }
    (c16, !c32)
}

/// The body is sealed: restored and clean, it is the file MB pinned. Gives its trailer CRC-16.
pub fn check_image(src: &impl Source) -> Result<u16, Why> {
    if src.len() < 8 || src.len() % 4 != 0 {
        return Err(Why::Image);
    }
    let (c16, c32) = clean_crcs(src);
    if c32 != SEAL {
        return Err(Why::Image);
    }
    Ok(c16)
}

/// Where the config record sits for an extent.
pub const fn config_at(slot: u32, sectors: u32) -> u32 {
    slot + sectors * SECTOR - CONFIG_FROM_END
}

/// The slot's sector `i` as the file (with its recomputed trailer) and the config tail.
fn compose(src: &impl Source, crc: u16, sectors: u32, cfg: Option<&[u8; config::LEN]>, i: u32, buf: &mut [u8; 4096]) {
    buf.fill(0xff);
    let len = src.len();
    let off = (i * SECTOR) as usize;
    if off < len {
        let n = (len - off).min(SECTOR as usize);
        src.fill(off, &mut buf[..n], true);
    }
    let c = crc.to_le_bytes();
    lay(buf, off, len, &[b'A', b'P', b'P', b'1', c[0], c[1], 1, 1]);
    if let Some(c) = cfg {
        lay(buf, off, ((sectors - 1) * SECTOR + SECTOR - CONFIG_FROM_END) as usize, c);
    }
}

fn same(media: &mut impl Media, at: u32, want: &[u8]) -> Option<bool> {
    let mut page = [0u8; PAGE as usize];
    for (i, w) in want.chunks(PAGE as usize).enumerate() {
        let p = &mut page[..w.len()];
        if !media.read(at + (i as u32) * PAGE, p) {
            return None;
        }
        if p != w {
            return Some(false);
        }
    }
    Some(true)
}

/// Writes the file (and the config record, when there is one) to `[slot, slot + sectors * 4096)`.
/// `media` must allow exactly that extent. Sectors that already match are left alone, so it can
/// be repeated; each written sector is read back. Nothing is written unless the image checks.
pub fn write_self(
    src: &impl Source,
    slot: u32,
    sectors: u32,
    cfg: Option<&[u8; config::LEN]>,
    media: &mut impl Media,
    buf: &mut [u8; 4096],
) -> Result<(), Why> {
    let crc = check_image(src)?;
    let reserve = if cfg.is_some() { CONFIG_FROM_END as usize } else { 0 };
    if slot % SECTOR != 0 || sectors == 0 || src.len() + 8 + reserve > (sectors * SECTOR) as usize {
        return Err(Why::Slot);
    }
    for i in 0..sectors {
        let at = slot + i * SECTOR;
        compose(src, crc, sectors, cfg, i, buf);
        match same(media, at, buf) {
            Some(true) => continue,
            Some(false) => {}
            None => return Err(Why::Verify),
        }
        if !media.erase(at) {
            return Err(Why::Erase);
        }
        for (p, page) in buf.chunks(PAGE as usize).enumerate() {
            if page.iter().all(|&b| b == 0xff) {
                continue;
            }
            if !media.program(at + (p as u32) * PAGE, page) {
                return Err(Why::Program);
            }
        }
        if same(media, at, buf) != Some(true) {
            return Err(Why::Verify);
        }
    }
    Ok(())
}

/// The first valid Wi-Fi config record among the slot ends in `slots` (sector count `sectors`),
/// then the original place (`config::AT`). `read` is the flash read.
pub fn find_config(
    mut read: impl FnMut(u32, &mut [u8]) -> bool,
    slots: &[u32],
    sectors: u32,
) -> Option<[u8; config::LEN]> {
    let mut raw = [0u8; config::LEN];
    for at in slots.iter().map(|&s| config_at(s, sectors)).chain([config::AT]) {
        if read(at, &mut raw) && config::parse(&raw).is_some() {
            return Some(raw);
        }
    }
    None
}
