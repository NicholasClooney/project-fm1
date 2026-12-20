// SPDX-License-Identifier: MIT
//! The FM-1's flash, through the kit's platform driver (the m-bootloader crate's SFC code).
//! Only built for the device. Every call goes through `guard::Guard`; nothing else may use it.
use crate::guard::Backend;
use crate::install::Media;
use kit::platform::{flash_capacity, flash_erase, flash_jedec, program, read};

pub struct Chip;

impl Media for Chip {
    fn erase(&mut self, at: u32) -> bool {
        flash_erase(core::ptr::null_mut(), at, 4096)
    }
    fn program(&mut self, at: u32, data: &[u8]) -> bool {
        program(at, data)
    }
    fn read(&mut self, at: u32, out: &mut [u8]) -> bool {
        read(at, out)
    }
}

impl Backend for Chip {
    const DRY: bool = false;
}

/// The two FM-1 chips m-bootloader knows (SPEC section 8.1), 1 MiB.
pub fn chip_ok() -> bool {
    matches!(flash_jedec() & 0xff_ffff, 0x856014 | 0xb36014) && flash_capacity() == 1 << 20
}
