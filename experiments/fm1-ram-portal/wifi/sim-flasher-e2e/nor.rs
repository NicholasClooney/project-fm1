// SPDX-License-Identifier: MIT
//! Synthetic 1 MiB NOR for the end-to-end rehearsal. Unlike `phase3/sim.rs` the whole
//! array is reachable, so a stray write into the MB or the slot area is caught by the
//! final comparison and by the touched-range log instead of being masked.
use crate::install::Media;

pub const SIZE: usize = 1 << 20;
pub const MB_END: usize = 0x4000;
pub const WIN_START: usize = 0x4000;
pub const WIN_END: usize = 0x93000;

#[derive(Clone)]
pub struct Nor {
    pub bytes: Vec<u8>,
    /// Count of erase and program calls since the last power cycle.
    pub ops: u32,
    /// Lose power during the mutating call with this zero-based index.
    pub cut_at: Option<u32>,
    /// Report success but store a flipped bit in the next program call.
    pub flip_next_program: bool,
    pub dead: bool,
    /// Every mutating call that touched bytes: (address, length).
    pub touched: Vec<(usize, usize)>,
}

impl Nor {
    pub fn new(bytes: Vec<u8>) -> Self {
        assert_eq!(bytes.len(), SIZE);
        Self { bytes, ops: 0, cut_at: None, flip_next_program: false, dead: false, touched: vec![] }
    }
    pub fn power_cycle(&mut self) {
        self.dead = false;
        self.cut_at = None;
        self.ops = 0;
        self.flip_next_program = false;
    }
    /// True when the call must tear (power lost mid-operation).
    fn tripped(&mut self) -> bool {
        let n = self.ops;
        self.ops += 1;
        if self.cut_at == Some(n) {
            self.dead = true;
        }
        self.dead
    }
}

impl Media for Nor {
    fn erase(&mut self, at: u32) -> bool {
        let at = at as usize;
        if self.dead || at % 4096 != 0 || at + 4096 > SIZE {
            return false;
        }
        let tear = self.tripped();
        self.touched.push((at, 4096));
        let block = &mut self.bytes[at..at + 4096];
        if tear {
            // First half erased, second half left in a partly erased state.
            block[..2048].fill(0xff);
            block[2048..].iter_mut().for_each(|b| *b &= 0x5a);
            return false;
        }
        block.fill(0xff);
        true
    }
    fn program(&mut self, at: u32, data: &[u8]) -> bool {
        let at = at as usize;
        if self.dead || data.is_empty() || data.len() > 256 - at % 256 || at + data.len() > SIZE {
            return false;
        }
        let tear = self.tripped();
        self.touched.push((at, data.len()));
        let page = &mut self.bytes[at..at + data.len()];
        if tear {
            let half = data.len() / 2;
            for (old, new) in page[..half].iter_mut().zip(data) {
                *old &= *new;
            }
            return false;
        }
        for (old, new) in page.iter_mut().zip(data) {
            *old &= *new; // NOR only clears bits
        }
        if core::mem::take(&mut self.flip_next_program) {
            page[0] ^= 1;
        }
        true
    }
    fn read(&mut self, at: u32, out: &mut [u8]) -> bool {
        let at = at as usize;
        if self.dead || out.is_empty() || at + out.len() > SIZE {
            return false;
        }
        out.copy_from_slice(&self.bytes[at..at + out.len()]);
        true
    }
}
