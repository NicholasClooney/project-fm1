// SPDX-License-Identifier: MIT
// Dry-run build: reads the flash, reports the sector plan, writes nothing. build.py copies this
// file to mode.rs. There is no switch at run time.
use crate::guard::{DryRun, Guard, Policy};

pub const WRITE: bool = false;
pub type Chosen = Guard<DryRun<crate::device::Chip>>;

pub const fn media() -> Guard<DryRun<crate::device::Chip>> {
    Guard::new(DryRun::new(crate::device::Chip), Policy::SLEEP3)
}

pub fn chip_ok() -> bool {
    crate::device::chip_ok()
}
