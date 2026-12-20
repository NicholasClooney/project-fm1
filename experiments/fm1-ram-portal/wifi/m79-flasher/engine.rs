// SPDX-License-Identifier: MIT
//! Package engine for the flasher. Derived from phase3/core.rs (the synthetic profile, left
//! untouched) and extended for the real Tidepool Sleep 3 container. CRCs establish neither
//! provenance nor bootability; the range guard, not this file, keeps writes in range.
//!
//! Accepted container (identity prefix of 20 blocks, then the image):
//!  - identity `FM-1_` plus 1 to 6 digits (any FM-1 firmware id, e.g. `FM-1_015`, `FM-1_8600`),
//!    then sentinels. Other boards and garbage are refused.
//!  - header at 0: 64-byte head, then 1 or 2 entries of 80 bytes. The head's `+10..` fields are
//!    all zero (phase3 fixture) or exactly M-VAVE's `4, 0x200, "AC791N"`.
//!  - member 0: raw `flash.bin`, offset 0x400, length 0x93000. Only this member is ever written.
//!  - member 1 (optional): `ota.bin`, type 0x64, directly after, 32-byte allocation. It is read
//!    for bounds and its CRC-16 only; its bytes are never written.
//!  - head total = file length minus the identity bytes, so the file ends with the last member.
//!  - padding between the entries and 0x400 is 0x00 or 0xFF.
const MEMBER: u32 = 0x400 + 20;
const META: usize = 224; // head 64 + two entries
const OTA_MAX: u32 = 0x20000;
const START: u32 = 0x4000;
// The mock old app occupies exactly this range. Everything else is protected.
const END: u32 = 0x93000;
const BLOCK: u32 = 4096;
const COUNT: u32 = (END - START) / BLOCK;
type Check<T = ()> = Result<T, &'static str>;

pub trait Media {
    fn erase(&mut self, at: u32) -> bool;
    fn program(&mut self, at: u32, data: &[u8]) -> bool;
    fn read(&mut self, at: u32, out: &mut [u8]) -> bool;
}

#[derive(Debug, Copy, Clone)]
pub struct Plan {
    pub first: u32,
    pub count: u32,
}

fn step(x: u16) -> u16 {
    (x << 1) ^ if x & 0x8000 != 0 { 0x1021 } else { 0 }
}

fn crc16(mut crc: u16, b: u8) -> u16 {
    crc ^= (b as u16) << 8;
    for _ in 0..8 {
        crc = step(crc);
    }
    crc
}

fn crc32(mut crc: u32, b: u8) -> u32 {
    crc ^= b as u32;
    for _ in 0..8 {
        crc = (crc >> 1) ^ if crc & 1 != 0 { 0xedb88320 } else { 0 };
    }
    crc
}

fn decode(bytes: &mut [u8]) {
    let mut key = 0xffff;
    for b in bytes {
        *b ^= key as u8;
        key = step(key);
    }
}

fn word(d: &[u8]) -> u16 {
    u16::from_le_bytes([d[0], d[1]])
}
fn long(d: &[u8]) -> u32 {
    u32::from_le_bytes([d[0], d[1], d[2], d[3]])
}

enum Phase {
    Closed,
    Checking,
    Ready,
}

pub struct Engine {
    phase: Phase,
    pos: u32,
    metadata: [u8; META],
    len: u32,
    ota: u32,
    ota_crc: u16,
    ota_crc_run: u16,
    ended: bool,
    raw: u16,
    sector: u32,
    checks: [u32; 256],
    next: u32,
}

impl Engine {
    pub const fn new() -> Self {
        Self {
            phase: Phase::Closed,
            pos: 0,
            metadata: [0; META],
            len: 0,
            ota: 0,
            ota_crc: 0,
            ota_crc_run: 0,
            ended: false,
            raw: 0,
            sector: !0,
            checks: [0; 256],
            next: 0,
        }
    }

    pub fn begin(&mut self, len: u32, chip: u32, capacity: u32) -> Check {
        self.phase = Phase::Closed;
        if chip != 0x856014 || capacity != 0x100000 {
            return Err("unsupported mock chip");
        }
        // The exact length follows from the header (flash.bin plus an optional ota.bin).
        if len < MEMBER + END {
            return Err("unexpected file length");
        }
        self.len = len;
        self.ota = 0;
        self.ota_crc = 0;
        self.ota_crc_run = 0;
        self.ended = false;
        // A complete check overwrites all used metadata and sector entries.
        self.pos = 0;
        self.next = 0;
        self.raw = 0;
        self.sector = !0;
        self.phase = Phase::Checking;
        Ok(())
    }

    fn header(&mut self) -> Check {
        let (h, e) = self.metadata.split_at_mut(64);
        decode(h);
        if word(h) != h[2..].iter().copied().fold(0, crc16) {
            return Err("header CRC");
        }
        let count = word(&h[8..]) as usize;
        if !(1..=2).contains(&count) {
            return Err("expected one or two members");
        }
        let e = &mut e[..count * 80];
        if word(&h[2..]) != e.iter().copied().fold(0, crc16) {
            return Err("list CRC");
        }
        for entry in e.chunks_mut(80) {
            decode(entry);
        }
        // The head's tail is zero (fixture) or M-VAVE's constants, never anything else.
        let zero = [0u8; 48];
        let mut mvave = [0u8; 48];
        mvave[..2].copy_from_slice(&4u16.to_le_bytes());
        mvave[2..6].copy_from_slice(&0x200u32.to_le_bytes());
        mvave[6..12].copy_from_slice(b"AC791N");
        if h[10..58] != zero && h[10..58] != mvave || h[58..].iter().any(|&b| b != 0) {
            return Err("unknown metadata");
        }
        let flash = &e[..80];
        if word(flash) != 0 || word(&flash[2..]) != 0 || &flash[64..] != b"flash.bin\0\0\0\0\0\0\0" {
            return Err("expected raw flash.bin");
        }
        // Exact constants exclude overflow, overlap, relocation and tail changes.
        if long(&flash[8..]) != 0x400 || long(&flash[12..]) != END {
            return Err("app bounds");
        }
        let alloc = long(&flash[16..]);
        if (alloc != 0 && alloc != END)
            || flash[6..8].iter().chain(&flash[20..64]).any(|&b| b != 0)
        {
            return Err("unknown metadata");
        }
        let mut total = 0x400 + END;
        if count == 2 {
            let ota = &e[80..];
            let (offset, size, alloc) = (long(&ota[8..]), long(&ota[12..]), long(&ota[16..]));
            if word(ota) != 0x64
                || word(&ota[2..]) != 1
                || &ota[64..] != b"ota.bin\0\0\0\0\0\0\0\0\0"
                || offset != 0x400 + END
                || size == 0
                || size > OTA_MAX
                || alloc != (size + 31) & !31
                || ota[6..8].iter().chain(&ota[20..64]).any(|&b| b != 0)
            {
                return Err("bad ota.bin entry");
            }
            self.ota = size;
            self.ota_crc = word(&ota[4..]);
            total += size;
        }
        // The image is the file without its 20 identity bytes, and ends with the last member.
        if long(&h[4..]) != total || self.len != 20 + total {
            return Err("image length");
        }
        Ok(())
    }

    pub fn feed(&mut self, data: &[u8]) -> Check {
        if !matches!(self.phase, Phase::Checking) {
            self.phase = Phase::Closed;
            return Err("no check");
        }
        self.phase = Phase::Closed;
        if data.len() > (self.len - self.pos) as usize {
            return Err("extra input");
        }
        for &b in data {
            let p = self.pos;
            self.pos += 1;
            if p < MEMBER {
                let block = p / 48;
                if block < 20 && p % 48 == 47 {
                    // After the first sentinel only sentinels follow.
                    if self.ended && b != 0x7d {
                        return Err("FM-1 identity or terminator");
                    }
                    self.ended |= b == 0x7d;
                    if !identity(block, b) {
                        return Err("FM-1 identity or terminator");
                    }
                } else {
                    let i = (p - block.min(20)) as usize;
                    if i < META {
                        self.metadata[i] = b;
                        if i == META - 1 {
                            self.header()?;
                        }
                    } else if b != 0 && b != 0xff {
                        return Err("unexpected prefix or padding");
                    }
                }
                continue;
            }
            if p < MEMBER + END {
                self.raw = crc16(self.raw, b);
            } else {
                // ota.bin: bounds and CRC only. It is never written.
                self.ota_crc_run = crc16(self.ota_crc_run, b);
            }
            if p >= MEMBER + START && p < MEMBER + END {
                self.sector = crc32(self.sector, b);
                let i = p - MEMBER - START;
                if i % BLOCK == BLOCK - 1 {
                    self.checks[(i / BLOCK) as usize] = !self.sector;
                    self.sector = !0;
                }
            }
        }
        self.phase = Phase::Checking;
        Ok(())
    }

    pub fn finish(&mut self) -> Check<Plan> {
        let phase = core::mem::replace(&mut self.phase, Phase::Closed);
        if !matches!(phase, Phase::Checking) || self.pos != self.len || self.len < MEMBER + END {
            return Err("incomplete check");
        }
        if self.raw != word(&self.metadata[68..]) {
            return Err("member CRC");
        }
        if self.ota != 0 && self.ota_crc_run != self.ota_crc {
            return Err("ota.bin CRC");
        }
        self.phase = Phase::Ready;
        Ok(Plan {
            first: MEMBER + START,
            count: COUNT,
        })
    }

    pub fn apply(&mut self, index: u32, bytes: &[u8; 4096], media: &mut impl Media) -> Check<bool> {
        let phase = core::mem::replace(&mut self.phase, Phase::Closed);
        if !matches!(phase, Phase::Ready) || index != self.next {
            return Err("unexpected sector");
        }
        if !bytes.iter().copied().fold(!0, crc32) != self.checks[index as usize] {
            return Err("sector CRC");
        }
        let at = START + index * BLOCK;
        if !matches_sector(media, at, bytes)? {
            if !media.erase(at) {
                return Err("erase failed");
            }
            for (i, page) in bytes.chunks(256).enumerate() {
                if !media.program(at + i as u32 * 256, page) {
                    return Err("program failed");
                }
            }
            if !matches_sector(media, at, bytes)? {
                return Err("readback mismatch");
            }
        }
        self.next += 1;
        let done = self.next == COUNT;
        if !done {
            self.phase = Phase::Ready;
        }
        Ok(done)
    }
}

/// Block `block` of the identity prefix: `FM-1_`, 1 to 6 digits, then sentinels (0x7d).
fn identity(block: u32, marker: u8) -> bool {
    let c = marker.wrapping_sub(block as u8 + 1);
    match block {
        0..=4 => marker != 0x7d && c == b"FM-1_"[block as usize],
        5 => c.is_ascii_digit() && marker != 0x7d,
        6..=10 => marker == 0x7d || c.is_ascii_digit(),
        _ => marker == 0x7d,
    }
}

fn matches_sector(media: &mut impl Media, at: u32, bytes: &[u8; 4096]) -> Check<bool> {
    let mut buf = [0; 512];
    for (i, chunk) in bytes.chunks(512).enumerate() {
        if !media.read(at + i as u32 * 512, &mut buf) {
            return Err("read failed");
        }
        if buf != chunk {
            return Ok(false);
        }
    }
    Ok(true)
}
