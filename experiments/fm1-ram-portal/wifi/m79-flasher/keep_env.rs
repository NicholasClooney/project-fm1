// SPDX-License-Identifier: MIT
//! Device side of the keep variants (M81): the running image as a `keep::Source`, the Wi-Fi
//! config found in the slot tails, and the USB MIDI reinstall request. Only built for the device
//! (tests have their own `keep_env`). Needs `kit` (flash read) and the app's linker symbols.
use crate::keep::{self, RamImage, Request};
use crate::keep_table;
use kit::platform::read;

/// Where MB (and MIDI RUN) load an app: the first byte of the image.
const APP_RAM: usize = 0x01C3_0000;

/// Part C's request: the tag, then a record that is zero until the phone patches it into the
/// file it sends. It is in `.data` (the tag is not zero), so it is part of the file.
#[used]
static mut REQUEST: [u8; keep::REQUEST_LEN] = *b"FM1-REINSTALL-V1\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0";

/// The seal word: `keep_seal.py` sets these 4 bytes so that the clean body's CRC-32 is `keep::SEAL`.
#[used]
static SEAL_MARK: [u8; 12] = *b"FM1-SEAL\0\0\0\0";

/// The pristine `.data`: `keep_seal.py` fills the header (offset and length of `.data` in the
/// file, u32 LE each) and the bytes `.data` had in the built file. The running app changes some
/// of `.data` (the session key, its clock, the launch words, the Wi-Fi record it consumes); this
/// copy puts it back, except for the request record. It is immutable (`.rodata`), so it is the same in RAM and in the file.
const FIXUP_MAX: usize = 256;
#[used]
static FIXUP: [u8; 16 + 8 + FIXUP_MAX] = {
    let mut a = [0u8; 16 + 8 + FIXUP_MAX];
    let m = *b"FM1-FIXUP";
    let mut i = 0;
    while i < m.len() {
        a[i] = m[i];
        i += 1;
    }
    a
};

unsafe extern "C" {
    static __payload_end: u8;
}

fn offset(p: *const u8) -> usize {
    p as usize - APP_RAM
}

/// The running image, as MB loaded it: its body in RAM with `.data` put back from `FIXUP`.
pub fn source() -> RamImage<'static, 2> {
    // Referenced so the linker keeps the seal word (keep_seal.py sets it).
    let _ = unsafe { core::ptr::read_volatile(&SEAL_MARK[8]) };
    // Opaque to the optimiser: the tool fills it after the build, so it is not the zeros it was compiled with.
    let fix: &'static [u8; 16 + 8 + FIXUP_MAX] = core::hint::black_box(&FIXUP);
    let at = u32::from_le_bytes([fix[16], fix[17], fix[18], fix[19]]) as usize;
    let len = (u32::from_le_bytes([fix[20], fix[21], fix[22], fix[23]]) as usize).min(FIXUP_MAX);
    // Safety: the image is the app's own, readable RAM from `APP_RAM` to the payload's end.
    let mem = unsafe {
        core::slice::from_raw_parts(APP_RAM as *const u8, (&raw const __payload_end) as usize - APP_RAM)
    };
    // The request record's 32 bytes are not in the copy (so the tag is in the file once): the
    // copy restores `.data` before and after them.
    let request = offset(core::ptr::addr_of!(REQUEST).cast());
    let split = request.saturating_sub(at).min(len);
    let after = (split + keep::REQUEST_LEN).min(len);
    RamImage {
        mem,
        fixes: [(at, &fix[24..24 + split]), (at + after, &fix[24 + after..24 + len])],
        request,
    }
}

/// The first valid Wi-Fi record in the slot tails or the original place.
pub fn config() -> Option<[u8; crate::config::LEN]> {
    keep::find_config(|at, out| read(at, out), &keep_table::SLOTS, keep_table::SECTORS)
}

/// Replaces `device::stored_config`: same contract, more places.
pub fn stored_config(name: &mut [u8; 33], pass: &mut [u8; 64]) -> bool {
    match config().as_ref().and_then(crate::config::parse) {
        Some((n, p)) => {
            *name = n;
            *pass = p;
            true
        }
        None => false,
    }
}

static mut PAGE_BUF: [u8; 4096] = [0; 4096];

/// A valid reinstall request in the file, or none. A request this build cannot honour is `Some`
/// with a reason and nothing is written.
fn request() -> Option<Result<Request, &'static str>> {
    // Safety: read once at start, as the app's other patch records are.
    let raw: [u8; keep::REQUEST_LEN] = unsafe { core::ptr::addr_of!(REQUEST).read_volatile() };
    let req = keep::parse_request(&raw)?;
    if req.variant != keep_table::VARIANT || req.sectors != keep_table::SECTORS {
        return Some(Err("Wrong build"));
    }
    if !keep_table::is_slot(req.slot) {
        return Some(Err("Slot not in table"));
    }
    Some(Ok(req))
}

/// The reinstall: when the file carries a valid request, write this app to the slot it names (and
/// nowhere else), read it back, and say how it went. `None` means no request: run as the portal.
#[inline(never)]
pub fn reinstall() -> Option<(bool, &'static str)> {
    let req = match request()? {
        Ok(req) => req,
        Err(why) => return Some((false, why)),
    };
    if !crate::mode::chip_ok() {
        return Some((false, "Wrong board"));
    }
    let mut media = crate::mode::media();
    if !crate::guard::Keepable::open_keep(
        &mut media,
        crate::guard::Range::new(req.slot, req.slot + req.sectors * 4096),
    ) {
        return Some((false, "Slot refused"));
    }
    let cfg = config();
    // Safety: used here only, once, from the app's single thread.
    let buf = unsafe { &mut *core::ptr::addr_of_mut!(PAGE_BUF) };
    let done = keep::write_self(&source(), req.slot, req.sectors, cfg.as_ref(), &mut media, buf);
    Some(match done {
        Ok(()) if crate::mode::WRITE => (true, "Written and verified"),
        Ok(()) => (true, "Dry run, nothing written"),
        Err(keep::Why::Image) => (false, "Image not clean"),
        Err(keep::Why::Slot) => (false, "Slot too small"),
        Err(_) => (false, "Write failed"),
    })
}
