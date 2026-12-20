// SPDX-License-Identifier: MIT
// Real-write build, made only by `build.py --write`. Erases and programs the Sleep 3 firmware
// range [0x04000, 0x93000), through the guard. build.py copies this file to mode.rs.
use crate::guard::{Guard, Policy};

pub const WRITE: bool = true;
pub type Chosen = Guard<crate::device::Chip>;

pub const fn media() -> Guard<crate::device::Chip> {
    Guard::new(crate::device::Chip, Policy::SLEEP3)
}

pub fn chip_ok() -> bool {
    crate::device::chip_ok()
}
