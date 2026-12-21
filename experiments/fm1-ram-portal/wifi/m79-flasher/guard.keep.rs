// SPDX-License-Identifier: MIT
//! Range guard and dry run for the flasher's flash access. No allocation, no_std-clean.
//!
//! Every erase, program and read passes `Guard` before it reaches the chip. A request outside
//! the allowed range, or touching a forbidden range, is refused and latches the guard: all later
//! calls fail until the next upload resets it. Forbidden ranges win over the allowed range, so a
//! mistake in `allowed` can never open the boot area or the flasher's own slot.
//!
//! KEEP VARIANT of guard.rs (M81): the same guard plus `open_keep`, which swaps the policy to the
//! flasher's own new slot for the self-write after a flash, and `close_keep`. `reset` restores the
//! base policy. Everything else is unchanged; the default build keeps using guard.rs.
//!
//! Layers, outermost first: engine -> `Guard` -> (`DryRun` or the chip). `DryRun` reads the real
//! flash and keeps one sector of shadow in RAM, so the engine's erase, program and read-back run
//! unchanged and nothing is written.
use crate::install::Media;

/// Half-open flash range `[start, end)`.
#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub struct Range {
    pub start: u32,
    pub end: u32,
}

impl Range {
    pub const fn new(start: u32, end: u32) -> Self {
        Self { start, end }
    }
    pub const fn overlaps(&self, at: u32, len: u32) -> bool {
        // Saturate: a hostile `at + len` must not wrap around to a harmless value.
        len != 0 && at < self.end && at.saturating_add(len) > self.start
    }
    pub const fn contains(&self, at: u32, len: u32) -> bool {
        match at.checked_add(len) {
            Some(end) => at >= self.start && end <= self.end,
            None => false,
        }
    }
}

/// M-Bootloader's area. Never writable by the flasher.
pub const BOOT: Range = Range::new(0x0000, 0x4000);
/// Where the flasher itself lives in flash for Tidepool Sleep 3 (the loader slot). Never writable.
pub const FLASHER_SLOT: Range = Range::new(0xB9000, 0xD9000);
/// Tidepool Sleep 3 firmware: `[0x04000, 0x93000)`, the Sleep 3 profile's `install_end`.
pub const SLEEP3_TARGET: Range = Range::new(0x4000, 0x93000);

pub const SECTOR: u32 = 4096;
pub const PAGE: u32 = 256;

#[derive(Debug, Copy, Clone)]
pub struct Policy {
    pub allowed: Range,
    pub forbidden: [Range; 2],
}

impl Policy {
    /// The only profile so far. The forbidden list is fixed here, not taken from the package.
    pub const SLEEP3: Policy = Policy {
        allowed: SLEEP3_TARGET,
        forbidden: [BOOT, FLASHER_SLOT],
    };

    /// True when `[at, at+len)` may be touched.
    pub fn permits(&self, at: u32, len: u32) -> bool {
        if len == 0 || at.checked_add(len).is_none() {
            return false;
        }
        !self.forbidden.iter().any(|r| r.overlaps(at, len)) && self.allowed.contains(at, len)
    }
}

#[derive(Debug, Default, Copy, Clone, PartialEq, Eq)]
pub struct Stats {
    pub erases: u32,
    pub programs: u32,
    pub reads: u32,
    /// Calls refused by the guard (range or alignment). Any non-zero value is a bug or an attack.
    pub denied: u32,
}

/// Media a `Guard` can wrap. `DRY` says whether writes reach the chip, for the reply and the page.
pub trait Backend: Media {
    const DRY: bool;
    /// Forget per-upload state (a dry run's shadow and counter).
    fn reset(&mut self) {}
}

/// Media that can open its own slot for the self-write (M81 keep variant).
pub trait Keepable: Audited {
    fn open_keep(&mut self, extent: Range) -> bool;
    fn close_keep(&mut self);
}

/// Counters a reply can report, whatever the media underneath.
pub trait Audited: Media {
    fn stats(&self) -> Stats;
    fn is_dry(&self) -> bool;
    /// Start of a new upload (`/check`): clears the latch and the counters.
    fn restart(&mut self);
}

pub struct Guard<M> {
    inner: M,
    policy: Policy,
    base: Policy,
    stats: Stats,
    tripped: bool,
}

impl<M: Backend> Guard<M> {
    pub const fn new(inner: M, policy: Policy) -> Self {
        Self {
            inner,
            policy,
            base: policy,
            stats: Stats {
                erases: 0,
                programs: 0,
                reads: 0,
                denied: 0,
            },
            tripped: false,
        }
    }

    /// Start a fresh upload: clears the latch and the counters.
    pub fn reset(&mut self) {
        self.policy = self.base;
        self.tripped = false;
        self.stats = Stats::default();
        self.inner.reset();
    }

    pub fn tripped(&self) -> bool {
        self.tripped
    }

    pub fn inner(&self) -> &M {
        &self.inner
    }

    /// Allows exactly `extent` (and nothing of the boot area or the firmware range) for the
    /// flasher's own file. False, with the policy unchanged, if the extent is not allowed.
    pub fn open_keep(&mut self, extent: Range) -> bool {
        let keep = Policy { allowed: extent, forbidden: [BOOT, self.base.allowed] };
        if extent.end > 1 << 20 || extent.start % SECTOR != 0 || extent.end % SECTOR != 0
            || !keep.permits(extent.start, extent.end.wrapping_sub(extent.start))
        {
            return false;
        }
        self.tripped = false;
        self.policy = keep;
        true
    }

    /// Back to the base policy (the latch stays as it is).
    pub fn close_keep(&mut self) {
        self.policy = self.base;
    }

    fn deny(&mut self) -> bool {
        self.tripped = true;
        self.stats.denied += 1;
        false
    }
}

impl<M: Backend> Media for Guard<M> {
    fn erase(&mut self, at: u32) -> bool {
        if self.tripped || at % SECTOR != 0 || !self.policy.permits(at, SECTOR) {
            return self.deny();
        }
        self.stats.erases += 1;
        self.inner.erase(at)
    }

    fn program(&mut self, at: u32, data: &[u8]) -> bool {
        let len = data.len() as u32;
        // One page at most, never across a page boundary: the chip would wrap inside the page.
        if self.tripped
            || len == 0
            || len > PAGE - at % PAGE
            || !self.policy.permits(at, len)
        {
            return self.deny();
        }
        self.stats.programs += 1;
        self.inner.program(at, data)
    }

    fn read(&mut self, at: u32, out: &mut [u8]) -> bool {
        if self.tripped || out.is_empty() || !self.policy.permits(at, out.len() as u32) {
            return self.deny();
        }
        self.stats.reads += 1;
        self.inner.read(at, out)
    }
}

impl<M: Backend> Audited for Guard<M> {
    fn stats(&self) -> Stats {
        self.stats
    }
    fn is_dry(&self) -> bool {
        M::DRY
    }
    fn restart(&mut self) {
        self.reset();
    }
}

impl<M: Backend> Keepable for Guard<M> {
    fn open_keep(&mut self, extent: Range) -> bool {
        Guard::open_keep(self, extent)
    }
    fn close_keep(&mut self) {
        Guard::close_keep(self)
    }
}

/// Reads the real flash and writes nothing. One sector of shadow lives in RAM.
pub struct DryRun<M> {
    chip: M,
    shadow: [u8; SECTOR as usize],
    at: Option<u32>,
    /// Sectors the engine would have erased and rewritten.
    pub would_write: u32,
}

impl<M: Media> DryRun<M> {
    pub const fn new(chip: M) -> Self {
        Self {
            chip,
            shadow: [0xff; SECTOR as usize],
            at: None,
            would_write: 0,
        }
    }

    pub fn chip(&self) -> &M {
        &self.chip
    }

    /// The shadow slice for `[at, at+len)` when it lies in the shadowed sector.
    fn window(&mut self, at: u32, len: usize) -> Option<&mut [u8]> {
        let base = self.at?;
        let off = at.checked_sub(base)? as usize;
        self.shadow.get_mut(off..off.checked_add(len)?)
    }
}

impl<M: Media> Media for DryRun<M> {
    fn erase(&mut self, at: u32) -> bool {
        if at % SECTOR != 0 {
            return false;
        }
        self.shadow.fill(0xff);
        self.at = Some(at);
        self.would_write += 1;
        true
    }

    fn program(&mut self, at: u32, data: &[u8]) -> bool {
        // Same rule as NOR: a program can only clear bits.
        let Some(page) = self.window(at, data.len()) else {
            return false;
        };
        if page.iter().zip(data).any(|(&old, &new)| old & new != new) {
            return false;
        }
        page.copy_from_slice(data);
        true
    }

    fn read(&mut self, at: u32, out: &mut [u8]) -> bool {
        match self.window(at, out.len()) {
            Some(src) => {
                out.copy_from_slice(src);
                true
            }
            None => self.chip.read(at, out),
        }
    }
}

impl<M: Media> Backend for DryRun<M> {
    const DRY: bool = true;
    fn reset(&mut self) {
        self.at = None;
        self.would_write = 0;
    }
}
