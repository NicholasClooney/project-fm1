// SPDX-License-Identifier: MIT
//! Synthetic FM-1 profile only. CRCs establish neither provenance nor bootability.
const MEMBER: u32 = 0x400 + 20;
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
    metadata: [u8; 144],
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
            metadata: [0; 144],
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
        if len != MEMBER + END {
            return Err("unexpected file length");
        }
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
        if word(&h[8..]) != 1 {
            return Err("expected one member");
        }
        if long(&h[4..]) != 0x400 + END {
            return Err("image length");
        }
        if word(&h[2..]) != e.iter().copied().fold(0, crc16) {
            return Err("list CRC");
        }
        decode(e);
        if word(e) != 0 || word(&e[2..]) != 0 || &e[64..] != b"flash.bin\0\0\0\0\0\0\0" {
            return Err("expected raw flash.bin");
        }
        // Exact constants exclude overflow, overlap, relocation and tail changes.
        if long(&e[8..]) != 0x400 || long(&e[12..]) != END {
            return Err("app bounds");
        }
        if h[10..]
            .iter()
            .chain(&e[6..8])
            .chain(&e[16..64])
            .any(|&b| b != 0)
        {
            return Err("unknown metadata");
        }
        Ok(())
    }

    pub fn feed(&mut self, data: &[u8]) -> Check {
        if !matches!(self.phase, Phase::Checking) {
            self.phase = Phase::Closed;
            return Err("no check");
        }
        self.phase = Phase::Closed;
        if data.len() > (MEMBER + END - self.pos) as usize {
            return Err("extra input");
        }
        for &b in data {
            let p = self.pos;
            self.pos += 1;
            if p < MEMBER {
                let block = p / 48;
                if block < 20 && p % 48 == 47 {
                    let marker = b"FM-1_015"
                        .get(block as usize)
                        .map_or(0x7d, |&c| c + block as u8 + 1);
                    if b != marker {
                        return Err("FM-1 identity or terminator");
                    }
                } else {
                    let i = (p - block.min(20)) as usize;
                    if i < 144 {
                        self.metadata[i] = b;
                        if i == 143 {
                            self.header()?;
                        }
                    } else if b != 0 {
                        return Err("unexpected prefix or padding");
                    }
                }
                continue;
            }
            self.raw = crc16(self.raw, b);
            if p >= MEMBER + START {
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
        if !matches!(phase, Phase::Checking) || self.pos != MEMBER + END {
            return Err("incomplete check");
        }
        if self.raw != word(&self.metadata[68..]) {
            return Err("member CRC");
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
