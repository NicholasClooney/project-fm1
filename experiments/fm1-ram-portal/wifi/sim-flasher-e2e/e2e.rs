// SPDX-License-Identifier: MIT
//! Host end-to-end rehearsal: MB load -> flasher -> upload -> write, over a synthetic
//! 1 MiB NOR. Generated inputs only, injected clock, no sockets, no device.
//! The flasher is the real m79-flasher receiver and guard (part 1) over the phase3 engine.
//! STUB (replace when part 2 lands, see README): `boot_mb` stands in for boot_sim.
#![allow(dead_code)]
#[path = "../phase3/core.rs"]
mod install;
#[path = "../phase3/upload.rs"]
mod upload;
#[path = "../phase35/receiver.rs"]
mod probe_receiver;
#[path = "../phase2/wire.rs"]
mod wire;
#[path = "../m79-flasher/guard.rs"]
mod guard;
#[path = "../m79-flasher/receiver.rs"]
mod receiver;
mod nor;

use guard::{Audited, Backend, DryRun, Guard, Policy};
use install::{Engine, Media};
use nor::{Nor, MB_END, SIZE, WIN_END, WIN_START};
use receiver::Flasher;
use std::cell::{Cell, RefCell, RefMut};
use std::process::Command;
use std::rc::Rc;

thread_local! {
    /// The board check of the real app (`device::chip_ok`), per test thread.
    static CHIP_OK: Cell<bool> = const { Cell::new(true) };
}
/// The `mode` module the real receiver expects: write build over the shared NOR.
mod mode {
    use super::*;
    pub type Chosen = Guard<Shared>;
    pub const fn media() -> Guard<Shared> {
        panic!("the harness builds the receiver with Flasher::with")
    }
    pub fn chip_ok() -> bool {
        CHIP_OK.with(Cell::get)
    }
}

/// The NOR behind the guard, also reachable by the harness for faults and inspection.
#[derive(Clone)]
struct Shared(Rc<RefCell<Nor>>);
impl Media for Shared {
    fn erase(&mut self, at: u32) -> bool { self.0.borrow_mut().erase(at) }
    fn program(&mut self, at: u32, d: &[u8]) -> bool { self.0.borrow_mut().program(at, d) }
    fn read(&mut self, at: u32, o: &mut [u8]) -> bool { self.0.borrow_mut().read(at, o) }
}
impl Backend for Shared {
    const DRY: bool = false;
}

const KEY: &[u8; 8] = b"TEST_123";
const IDLE_TIMEOUT_MS: u64 = 5000;
const FIRST: usize = 0x4414;
const SECTORS: usize = 143;

fn fixture(arg: &str) -> Vec<u8> {
    let out = Command::new("python3").args(["-B", "wifi/phase3/fixture.py", arg]).output().unwrap();
    assert!(out.status.success());
    out.stdout
}

fn crc32(data: &[u8]) -> u32 {
    data.iter().fold(!0u32, |mut c, &b| {
        c ^= b as u32;
        for _ in 0..8 {
            c = (c >> 1) ^ if c & 1 != 0 { 0xedb88320 } else { 0 };
        }
        c
    }) ^ !0
}

// ---- the synthetic unit: MB, old app, slot area -------------------------------------

fn mb_image() -> Vec<u8> {
    let mut mb = vec![0u8; MB_END];
    mb[..8].copy_from_slice(b"MBSIM001");
    for i in 8..MB_END - 4 {
        mb[i] = (i * 7 + (i >> 8)) as u8;
    }
    let crc = crc32(&mb[..MB_END - 4]);
    mb[MB_END - 4..].copy_from_slice(&crc.to_le_bytes());
    mb
}

fn initial_nor() -> Nor {
    let mut b = vec![0u8; SIZE];
    b[..MB_END].copy_from_slice(&mb_image());
    for (i, x) in b[WIN_START..WIN_END].iter_mut().enumerate() {
        *x = (i as u8) ^ 0x5c; // old app
    }
    for (i, x) in b[WIN_END..].iter_mut().enumerate() {
        *x = (i * 13 + 1) as u8; // slots and saves
    }
    Nor::new(b)
}

/// Whole-array oracle: everything as before, window replaced by the new app.
fn expected_after(before: &[u8]) -> Vec<u8> {
    let oracle = fixture("oracle");
    let mut e = before.to_vec();
    e[WIN_START..WIN_END].copy_from_slice(&oracle[WIN_START..WIN_END]);
    e
}

// ---- the device: MB load -> flasher ---------------------------------------------------

/// STUB for part 2's boot_sim: checks the MB the way a loader would and hands over.
fn boot_mb(nor: &Nor) -> Result<(), &'static str> {
    let mb = &nor.bytes[..MB_END];
    if &mb[..8] != b"MBSIM001" {
        return Err("no MB magic");
    }
    if crc32(&mb[..MB_END - 4]).to_le_bytes() != mb[MB_END - 4..] {
        return Err("MB CRC");
    }
    Ok(())
}

struct Device<M: Audited = Guard<Shared>> {
    shared: Shared,
    flasher: Box<Flasher<M>>,
    now: u64,
    last: u64,
    open: bool,
}

impl Device {
    fn power_on(nor: Nor) -> Result<Self, &'static str> {
        let shared = Shared(Rc::new(RefCell::new(nor)));
        let media = Guard::new(shared.clone(), Policy::SLEEP3);
        Device::boot(shared, media)
    }
    fn power_loss(self) -> Nor {
        let nor = self.shared.0.borrow().clone();
        nor // RAM state dies with the Device; only the NOR survives
    }
}

impl<M: Audited> Device<M> {
    fn boot(shared: Shared, media: M) -> Result<Self, &'static str> {
        shared.0.borrow_mut().power_cycle();
        boot_mb(&shared.0.borrow())?;
        // The flasher lives in RAM only: a fresh receiver on every boot.
        Ok(Self { shared, flasher: Box::new(Flasher::with(media)), now: 0, last: 0, open: false })
    }
    fn nor(&self) -> RefMut<'_, Nor> {
        self.shared.0.borrow_mut()
    }
    /// Injected clock: drop a stalled request, as the transport timeout would.
    fn advance(&mut self, ms: u64) {
        self.now += ms;
        if self.open && self.now - self.last > IDLE_TIMEOUT_MS {
            self.flasher.abort();
            self.open = false;
        }
    }
    fn headers(path: &str, len: usize, key: &[u8]) -> Vec<u8> {
        let mut h = format!("POST {path} HTTP/1.1\r\nContent-Length: {len}\r\n").into_bytes();
        h.extend_from_slice(key);
        h.extend_from_slice(b"\r\n");
        h
    }
    /// Open a request and send only `sent` body bytes, then go quiet.
    fn start_partial(&mut self, path: &str, len: usize, sent: &[u8]) -> Result<(), u16> {
        self.last = self.now;
        self.flasher.start(&Self::headers(path, len, b"X-FM1: TEST_123\r\n"), KEY)?;
        self.open = true;
        self.flasher.feed(sent)
    }
    /// Feed a request in 1500-byte fragments. `cut` models a connection lost after that
    /// many bytes of the whole stream. Returns the HTTP status and the JSON body.
    fn request(&mut self, path: &str, body: &[u8], key: &[u8], cut: Option<usize>) -> (u16, String) {
        let head = Self::headers(path, body.len(), key);
        let hlen = head.len();
        let mut wire = head;
        wire.extend_from_slice(body);
        let wire = &wire[..cut.map_or(wire.len(), |c| c.min(wire.len()))];
        if wire.len() < hlen {
            return (400, String::new());
        }
        if let Err(code) = self.flasher.start(&wire[..hlen], KEY) {
            return (code, String::new()); // a refused competitor does not feed the owner's timer
        }
        self.last = self.now;
        self.open = true;
        for frag in wire[hlen..].chunks(1500) {
            if let Err(code) = self.flasher.feed(frag) {
                self.open = false;
                return (code, String::new());
            }
        }
        self.open = false;
        if cut.is_some() && wire.len() < hlen + body.len() {
            self.flasher.abort(); // EOF before the body ended
            return (400, String::new());
        }
        let mut out = [0u8; 64];
        match self.flasher.finish(&mut out) {
            Ok(n) => (200, String::from_utf8_lossy(&out[..n]).to_string()),
            Err(code) => (code, String::new()),
        }
    }
    fn post(&mut self, path: &str, body: &[u8]) -> (u16, String) {
        self.request(path, body, b"X-FM1: TEST_123\r\n", None)
    }
    fn check(&mut self, pkg: &[u8]) -> Result<u32, String> {
        let (s, t) = self.post("/check", pkg);
        if s != 200 {
            return Err(format!("check rejected: {s}"));
        }
        let id = t.split("\"id\":").nth(1).unwrap().split(',').next().unwrap();
        Ok(id.parse().unwrap())
    }
    /// Browser behaviour: preflight, then every sector in order. Ok(true) = acknowledged done.
    fn upload(&mut self, pkg: &[u8]) -> Result<bool, String> {
        let id = self.check(pkg)?;
        let mut done = false;
        for i in 0..SECTORS {
            let at = FIRST + i * 4096;
            let (s, t) = self.post(&format!("/sector/{id}/{i}"), &pkg[at..at + 4096]);
            if s != 200 {
                return Err(format!("sector {i} rejected: {s}"));
            }
            assert!(t.contains("\"denied\":0"), "guard denied a call: {t}");
            done = t.contains("\"done\":true");
            assert_eq!(done, i + 1 == SECTORS, "done flag at sector {i}");
        }
        Ok(done)
    }
}

fn assert_outside_untouched(nor: &Nor, before: &[u8]) {
    assert_eq!(&nor.bytes[..MB_END], &before[..MB_END], "MB changed");
    assert_eq!(&nor.bytes[WIN_END..], &before[WIN_END..], "slot area changed");
    for &(at, n) in &nor.touched {
        assert!(at >= WIN_START && at + n <= WIN_END, "write outside window at {at:#x}+{n}");
    }
}

// ---- tests -----------------------------------------------------------------------------

#[test]
fn happy_path_replaces_only_the_window() {
    let pkg = fixture("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    assert_eq!(dev.upload(&pkg), Ok(true));
    assert_outside_untouched(&dev.nor(), &before.bytes);
    assert_eq!(dev.nor().bytes, expected_after(&before.bytes));
    // A second upload of the same package is a no-op: every sector already matches.
    let ops = dev.nor().ops;
    assert_eq!(dev.upload(&pkg), Ok(true));
    assert_eq!(dev.nor().ops, ops, "identical sectors must not be rewritten");
}

#[test]
fn damaged_mb_never_reaches_the_flasher() {
    let mut n = initial_nor();
    n.bytes[100] ^= 1;
    assert!(Device::power_on(n).is_err());
}

#[test]
fn bad_oversized_and_wrong_board_packages_are_rejected() {
    let good = fixture("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    let mut bad: Vec<(String, Vec<u8>)> = vec![];
    for case in ["ota", "resource", "extra", "overflow", "overlap", "unaligned", "unknown",
                 "short", "protected", "partial", "index", "address", "name", "length", "multi"] {
        bad.push((case.into(), fixture(case)));
    }
    for p in [0usize, 47, 70, 431, 959, 1044, good.len() - 1] {
        let mut b = good.clone();
        b[p] ^= 1;
        bad.push((format!("flip {p}"), b));
    }
    // Wrong board: every identity marker byte (48 * block + 47) breaks the FM-1 check.
    for block in 0..8 {
        let mut b = good.clone();
        b[48 * block + 47] ^= 0x20;
        bad.push((format!("wrong board marker {block}"), b));
    }
    bad.push(("truncated".into(), good[..good.len() - 1].to_vec()));
    let mut extra = good.clone();
    extra.push(0);
    bad.push(("trailing byte".into(), extra));
    let mut huge = good.clone();
    huge.resize(3 << 20, 0); // oversized: beyond the 2 MiB request limit
    bad.push(("oversized 3 MiB".into(), huge));
    bad.push(("empty".into(), vec![]));
    for (name, pkg) in &bad {
        assert!(dev.upload(pkg).is_err(), "{name} was accepted");
        let sector = &good[FIRST..FIRST + 4096];
        // A rejected preflight must not leave a usable plan behind.
        assert_ne!(dev.post("/sector/1/0", sector).0, 200, "{name}: stale plan");
        assert_eq!(dev.nor().bytes, before.bytes, "{name} changed the array");
        assert!(dev.nor().touched.is_empty(), "{name} touched flash");
    }
    // Wrong board from the device side: the engine refuses another JEDEC id or capacity.
    for (chip, cap) in [(0, 1u32 << 20), (0x856014, 1 << 21), (0xef4015, 1 << 20)] {
        let mut e = Engine::new();
        assert!(e.begin(good.len() as u32, chip, cap).is_err());
    }
    // And after all that the good package still goes through.
    assert_eq!(dev.upload(&good), Ok(true));
    assert_eq!(dev.nor().bytes, expected_after(&before.bytes));
}

#[test]
fn protocol_misuse_is_rejected() {
    let pkg = fixture("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    // Missing and wrong key, sector before any check.
    assert_eq!(dev.request("/check", &pkg, b"", None).0, 400);
    assert_eq!(dev.request("/check", &pkg, b"X-FM1: WRONG_12\r\n", None).0, 400);
    assert_ne!(dev.post("/sector/1/0", &pkg[FIRST..FIRST + 4096]).0, 200);
    // Out of order, changed sector, short sector body.
    let id = dev.check(&pkg).unwrap();
    assert_ne!(dev.post(&format!("/sector/{id}/1"), &pkg[FIRST + 4096..FIRST + 8192]).0, 200);
    let id = dev.check(&pkg).unwrap();
    let mut changed = pkg[FIRST..FIRST + 4096].to_vec();
    changed[0] ^= 1;
    assert_ne!(dev.post(&format!("/sector/{id}/0"), &changed).0, 200);
    let id = dev.check(&pkg).unwrap();
    assert_ne!(dev.post(&format!("/sector/{id}/0"), &pkg[FIRST..FIRST + 4095]).0, 200);
    assert_outside_untouched(&dev.nor(), &before.bytes);
    assert!(dev.nor().touched.is_empty());
}

#[test]
fn dropped_connection_and_stall_recover_by_reupload() {
    let pkg = fixture("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    let id = dev.check(&pkg).unwrap();
    let s0 = &pkg[FIRST..FIRST + 4096];
    assert_eq!(dev.post(&format!("/sector/{id}/0"), s0).0, 200);
    // Connection lost in the middle of sector 1.
    let s1 = &pkg[FIRST + 4096..FIRST + 8192];
    assert_eq!(dev.request(&format!("/sector/{id}/1"), s1, b"X-FM1: TEST_123\r\n", Some(150)).0, 400);
    assert_ne!(dev.post(&format!("/sector/{id}/1"), s1).0, 200, "plan must be gone");
    // A request that stalls mid-body is dropped by the injected clock, then re-upload works.
    dev.start_partial("/check", pkg.len(), &pkg[..10]).unwrap();
    dev.advance(IDLE_TIMEOUT_MS - 1);
    // While it waits, a competing request is refused without disturbing the owner.
    assert_eq!(dev.request("/check", &pkg, b"X-FM1: TEST_123\r\n", None).0, 409);
    dev.advance(2);
    assert!(!dev.open, "stalled request not dropped");
    assert_eq!(dev.upload(&pkg), Ok(true));
    assert_outside_untouched(&dev.nor(), &before.bytes);
    assert_eq!(dev.nor().bytes, expected_after(&before.bytes));
}

#[test]
fn readback_mismatch_stops_and_reupload_completes() {
    let pkg = fixture("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    dev.nor().flip_next_program = true;
    let err = dev.upload(&pkg).unwrap_err();
    assert!(err.contains("sector 0"), "{err}");
    assert_eq!(dev.upload(&pkg), Ok(true));
    assert_outside_untouched(&dev.nor(), &before.bytes);
    assert_eq!(dev.nor().bytes, expected_after(&before.bytes));
}

/// Power loss at one mutating operation, then reboot (RAM state gone) and re-upload.
fn power_cut_then_recover(pkg: &[u8], cut: u32, want: &[u8], before: &Nor) {
    let mut dev = Device::power_on(before.clone()).unwrap();
    dev.nor().cut_at = Some(cut);
    let r = dev.upload(pkg);
    assert!(r.is_err(), "cut {cut}: reported success after power loss");
    assert!(dev.nor().dead, "cut {cut}: fault not reached");
    let nor = dev.power_loss();
    assert_outside_untouched(&nor, &before.bytes); // torn flash stays inside the window
    let mut dev = Device::power_on(nor).expect("MB survives a torn window write");
    assert_eq!(dev.upload(pkg), Ok(true), "cut {cut}: re-upload did not complete");
    assert_outside_untouched(&dev.nor(), &before.bytes);
    assert_eq!(dev.nor().bytes, want, "cut {cut}: final array differs from the oracle");
}

#[test]
fn power_loss_is_recoverable_by_reupload() {
    let pkg = fixture("");
    let before = initial_nor();
    let want = expected_after(&before.bytes);
    let per_sector = 17; // one erase + sixteen 256-byte programs
    let full = std::env::var("E2E_FULL").is_ok();
    let mut cuts: Vec<u32> = vec![];
    for sector in [0u32, 1, 70, 141, 142] {
        cuts.extend((0..per_sector).map(|k| sector * per_sector + k));
    }
    if full {
        cuts = (0..SECTORS as u32 * per_sector).collect();
    }
    for cut in cuts {
        power_cut_then_recover(&pkg, cut, &want, &before);
    }
}

#[test]
fn power_loss_between_upload_and_ack_still_converges() {
    // Last sector written, acknowledgement never delivered: the browser retries it all.
    let pkg = fixture("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    let id = dev.check(&pkg).unwrap();
    for i in 0..SECTORS - 1 {
        let at = FIRST + i * 4096;
        assert_eq!(dev.post(&format!("/sector/{id}/{i}"), &pkg[at..at + 4096]).0, 200);
    }
    let last = FIRST + (SECTORS - 1) * 4096;
    let mut full = dev.request(&format!("/sector/{id}/{}", SECTORS - 1), &pkg[last..last + 4096],
                               b"X-FM1: TEST_123\r\n", None);
    full.1.clear(); // ack lost
    let mut dev = Device::power_on(dev.power_loss()).unwrap();
    assert_eq!(dev.upload(&pkg), Ok(true));
    assert_eq!(dev.nor().bytes, expected_after(&before.bytes));
}

#[test]
fn media_trait_object_is_full_array() {
    // Guards the model itself: the NOR really reaches the MB and the slots.
    let mut n = initial_nor();
    assert!(n.erase(0));
    assert!(n.bytes[..4096].iter().all(|&b| b == 0xff));
    assert!(n.erase((SIZE - 4096) as u32));
}

#[test]
fn wrong_board_device_refuses_every_request() {
    let pkg = fixture("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    CHIP_OK.with(|c| c.set(false)); // unknown JEDEC or capacity
    assert!(dev.upload(&pkg).is_err());
    assert!(dev.nor().touched.is_empty());
    CHIP_OK.with(|c| c.set(true));
    assert_eq!(dev.upload(&pkg), Ok(true));
}

#[test]
fn default_session_key_is_refused() {
    let pkg = fixture("");
    let mut dev = Device::power_on(initial_nor()).unwrap();
    let head = Device::<Guard<Shared>>::headers("/check", pkg.len(), b"X-FM1: 00000000\r\n");
    assert_eq!(dev.flasher.start(&head, b"00000000"), Err(403));
}

#[test]
fn dry_run_reads_but_never_writes() {
    let pkg = fixture("");
    let before = initial_nor();
    let shared = Shared(Rc::new(RefCell::new(before.clone())));
    let media = Guard::new(DryRun::new(shared.clone()), Policy::SLEEP3);
    let mut dev: Device<_> = Device::boot(shared, media).unwrap();
    assert_eq!(dev.upload(&pkg), Ok(true));
    assert_eq!(dev.nor().bytes, before.bytes);
    assert!(dev.nor().touched.is_empty());
    let id = dev.check(&pkg).unwrap();
    let t = dev.post(&format!("/sector/{id}/0"), &pkg[FIRST..FIRST + 4096]).1;
    assert!(t.contains("\"dry\":true"), "{t}");
}

#[test]
fn guard_refuses_mb_flasher_slot_and_wrapped_addresses() {
    let before = initial_nor();
    let shared = Shared(Rc::new(RefCell::new(before.clone())));
    let mut g = Guard::new(shared.clone(), Policy::SLEEP3);
    assert!(!g.erase(0)); // MB; latches
    assert!(!g.erase(0x4000)); // latched: even a legal call fails until the next upload
    g.restart();
    assert!(!g.program(0x3f00, &[0; 16]));
    g.restart();
    assert!(!g.erase(0xB9000));
    g.restart();
    assert!(!g.program(0xD8FF0, &[0; 16]));
    g.restart();
    assert!(!g.program(u32::MAX - 3, &[0; 8]));
    g.restart();
    assert!(!g.erase(0x93000)); // first sector past the window
    g.restart();
    assert!(g.erase(0x92000)); // last sector inside it
    assert_eq!(&shared.0.borrow().bytes[..0x92000], &before.bytes[..0x92000]);
    assert_eq!(&shared.0.borrow().bytes[0x93000..], &before.bytes[0x93000..]);
}
