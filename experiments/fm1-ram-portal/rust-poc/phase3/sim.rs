// SPDX-License-Identifier: MIT
//! Host-only NOR. Even malformed calls cannot reach the protected regions.
use crate::install::Media;

pub struct Flash {
    pub(crate) bytes: Box<[u8]>,
}

impl Flash {
    pub fn new() -> Self {
        Self {
            bytes: vec![0xa5; 1 << 20].into_boxed_slice(),
        }
    }

    fn range(&mut self, at: u32, n: usize) -> Option<&mut [u8]> {
        let start = at as usize;
        let end = start.checked_add(n)?;
        if start < 0x4000 || end > 0x93000 {
            return None;
        }
        self.bytes.get_mut(start..end)
    }
}

impl Media for Flash {
    fn erase(&mut self, at: u32) -> bool {
        if at % 4096 != 0 {
            return false;
        }
        let Some(block) = self.range(at, 4096) else {
            return false;
        };
        block.fill(0xff);
        true
    }
    fn program(&mut self, at: u32, data: &[u8]) -> bool {
        if data.is_empty() || data.len() > 256 - (at % 256) as usize {
            return false;
        }
        let Some(page) = self.range(at, data.len()) else {
            return false;
        };
        if page.iter().zip(data).any(|(&old, &new)| old & new != new) {
            return false;
        }
        page.copy_from_slice(data);
        true
    }
    fn read(&mut self, at: u32, out: &mut [u8]) -> bool {
        if out.is_empty() || out.len() > 512 {
            return false;
        }
        let Some(src) = self.range(at, out.len()) else {
            return false;
        };
        out.copy_from_slice(src);
        true
    }
}
