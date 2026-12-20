// SPDX-License-Identifier: MIT
//! Host end-to-end rehearsal: MB load -> flasher -> upload -> write, over a synthetic
//! 1 MiB NOR. Generated inputs only, injected clock, no sockets, no device.
//! The flasher is the real m79-flasher receiver and guard (part 1) over the phase3 engine.
//! The MB's WIFI item is the real loader (part 2, `m79-mb-wifi-menu/overlay/rust/src/wifi.rs`
//! and its constants in `wifi_slot.rs`) over small shims for the upstream crate's helpers.
//! The upstream boot simulator itself is covered by part 2's own tests, not run here.
#![allow(dead_code)]
#[path = "../m79-flasher/engine.rs"]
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
#[path = "../m79-mb-wifi-menu/overlay/rust/src/wifi_slot.rs"]
mod wifi_slot;
#[path = "../m79-mb-wifi-menu/overlay/rust/src/wifi.rs"]
mod wifi;
#[path = "../m79-flasher/config.rs"]
mod config;
#[path = "../m79-flasher/session_key.rs"]
mod session_key;
mod nor;

macro_rules! text {
    ($s:literal) => {
        $s
    };
}
pub(crate) use text;

/// Shims for the upstream bootloader crate's `formats` and `hw` that `wifi.rs` imports.
mod hw {
    pub type Text = &'static str;
}
mod formats {
    pub trait Flash {
        fn capacity(&self) -> u32;
        fn read_inside(&self, address: u32, dst: &mut [u8]) -> bool;
        fn read(&self, address: u32, dst: &mut [u8]) -> bool {
            match address.checked_add(dst.len() as u32) {
                Some(end) if end <= self.capacity() => self.read_inside(address, dst),
                _ => false,
            }
        }
    }
    /// CRC-16/XMODEM.
    pub fn crc16(mut crc: u16, data: &[u8]) -> u16 {
        for &b in data {
            crc ^= (b as u16) << 8;
            for _ in 0..8 {
                crc = (crc << 1) ^ if crc & 0x8000 != 0 { 0x1021 } else { 0 };
            }
        }
        crc
    }
    pub fn le16(d: &[u8], at: usize) -> u16 {
        u16::from_le_bytes([d[at], d[at + 1]])
    }
    pub fn le32(d: &[u8], at: usize) -> u32 {
        u32::from_le_bytes([d[at], d[at + 1], d[at + 2], d[at + 3]])
    }
}

use formats::Flash;
use wifi::{Pin, Refusal};
use wifi_slot::{SLOT, SLOT_SIZE};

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

/// Synthetic package in the real Sleep 3 layout (flash.bin plus ota.bin, no real bytes).
fn real(case: &str) -> Vec<u8> {
    let out = Command::new("python3").args(["-B", "wifi/m79-flasher/fixture_real.py", case]).output().unwrap();
    assert!(out.status.success(), "fixture_real {case}");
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
    let slot = SLOT as usize;
    b[slot..slot + SLOT_SIZE as usize].fill(0xff);
    b[slot..slot + app_file().len()].copy_from_slice(&app_file());
    b[config::AT as usize..config::AT as usize + 4096].copy_from_slice(&config_sector(SSID, PASS));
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

/// A synthetic flasher image as m-apps would build it: body plus the 8-byte APP1 trailer.
fn app_file() -> Vec<u8> {
    let n = 20_001;
    let mut f: Vec<u8> = (0..n).map(|i| (i * 31 + 7) as u8).collect();
    f[n - 8..n - 4].copy_from_slice(b"APP1");
    let crc = formats::crc16(0, &f[..n - 8]);
    f[n - 4..n - 2].copy_from_slice(&crc.to_le_bytes());
    f[n - 2] = 1;
    f[n - 1] = 1;
    f
}

const SSID: &str = "SimNet";
const PASS: &str = "simpass123";

/// The config sector built from the layout table in config.rs, independent of its parser.
fn config_sector(ssid: &str, pass: &str) -> Vec<u8> {
    let mut r = b"FM1WCFG1".to_vec();
    r.extend_from_slice(&[1, ssid.len() as u8, pass.len() as u8, 0]);
    r.extend_from_slice(ssid.as_bytes());
    r.resize(45, 0);
    r.extend_from_slice(pass.as_bytes());
    r.resize(109, 0);
    r.extend_from_slice(&crc32(&r).to_le_bytes());
    assert_eq!(r.len(), config::LEN);
    r.resize(4096, 0xff);
    r
}

fn expected_config() -> ([u8; 33], [u8; 64]) {
    let (mut a, mut b) = ([0u8; 33], [0u8; 64]);
    a[..SSID.len()].copy_from_slice(SSID.as_bytes());
    b[..PASS.len()].copy_from_slice(PASS.as_bytes());
    (a, b)
}

/// What the flasher does at start: read the record from the slot tail (the app reads the
/// chip directly; only writes are guarded) and fall back to None on any defect.
fn read_config(nor: &Nor) -> Option<([u8; 33], [u8; 64])> {
    let mut raw = [0u8; config::LEN];
    NorFlash(nor).read(config::AT, &mut raw);
    config::parse(&raw)
}

/// What `wifi_slot.py pin` would write for that file.
fn app_pin() -> Pin {
    let f = app_file();
    Pin { len: f.len() as u32, sha256: wifi::sha256(&f) }
}

struct NorFlash<'a>(&'a Nor);
impl Flash for NorFlash<'_> {
    fn capacity(&self) -> u32 {
        SIZE as u32
    }
    fn read_inside(&self, at: u32, dst: &mut [u8]) -> bool {
        dst.copy_from_slice(&self.0.bytes[at as usize..][..dst.len()]);
        true
    }
}

/// MB load: the MB itself must be intact, then the WIFI item loads the pinned app into RAM.
fn boot_mb(nor: &Nor, pin: &Pin) -> Result<Vec<u8>, String> {
    let mb = &nor.bytes[..MB_END];
    if &mb[..8] != b"MBSIM001" {
        return Err("no MB magic".into());
    }
    if crc32(&mb[..MB_END - 4]).to_le_bytes() != mb[MB_END - 4..] {
        return Err("MB CRC".into());
    }
    let mut ram = vec![0u8; pin.len as usize]; // stands for 0x01C30000..
    wifi::load(&NorFlash(nor), pin, &mut ram).map_err(|r| format!("{r:?}"))?;
    Ok(ram)
}

struct Device<M: Audited = Guard<Shared>> {
    shared: Shared,
    flasher: Box<Flasher<M>>,
    now: u64,
    last: u64,
    open: bool,
    /// The app image the MB copied to APP_RAM.
    ram: Vec<u8>,
    /// The Wi-Fi config the flasher read from the slot tail; None means fall back.
    config: Option<([u8; 33], [u8; 64])>,
}

impl Device {
    fn power_on(nor: Nor) -> Result<Self, String> {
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
    fn boot(shared: Shared, media: M) -> Result<Self, String> {
        Self::boot_with(shared, media, &app_pin())
    }
    fn boot_with(shared: Shared, media: M, pin: &Pin) -> Result<Self, String> {
        shared.0.borrow_mut().power_cycle();
        let ram = boot_mb(&shared.0.borrow(), pin)?;
        let config = read_config(&shared.0.borrow());
        // The flasher lives in RAM only: a fresh receiver on every boot.
        Ok(Self { shared, flasher: Box::new(Flasher::with(media)), now: 0, last: 0, open: false, ram, config })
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

fn assert_config_sector_untouched(nor: &Nor) {
    let at = config::AT as usize;
    assert_eq!(&nor.bytes[at..at + 4096], &config_sector(SSID, PASS)[..], "config sector changed");
}

fn assert_outside_untouched(nor: &Nor, before: &[u8]) {
    assert_config_sector_untouched(nor);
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
    assert_eq!(dev.ram, app_file(), "MB must copy the pinned app to RAM byte for byte");
    assert_eq!(dev.config, Some(expected_config()), "flasher must read the slot-tail record");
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
    assert_eq!(dev.config, Some(expected_config()), "cut {cut}: config lost");
    assert_eq!(dev.upload(pkg), Ok(true), "cut {cut}: re-upload did not complete");
    assert_config_sector_untouched(&dev.nor());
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

#[test]
fn slot_constants_agree_with_the_flasher_guard() {
    // Part 1 forbids writing exactly the window that part 2 loads from.
    assert_eq!(SLOT, guard::FLASHER_SLOT.start);
    assert_eq!(SLOT + SLOT_SIZE, guard::FLASHER_SLOT.end);
    assert_eq!(wifi::APP_RAM, 0x01c3_0000);
    assert!(guard::SLEEP3_TARGET.end <= SLOT);
}

#[test]
fn mb_load_refuses_unpinned_or_untrusted_slot() {
    let boot = |nor: Nor, pin: &Pin| {
        let shared = Shared(Rc::new(RefCell::new(nor)));
        let media = Guard::new(shared.clone(), Policy::SLEEP3);
        Device::boot_with(shared, media, pin).map(|d| d.ram.len())
    };
    let good = initial_nor();
    let pin = app_pin();
    assert_eq!(boot(good.clone(), &pin), Ok(20_001));
    // The committed state of wifi_slot.rs pins nothing.
    assert_eq!(boot(good.clone(), &wifi::PIN), Err(format!("{:?}", Refusal::NotPinned)));
    let slot = SLOT as usize;
    let end = slot + 20_001;
    let mut flip = good.clone();
    flip.bytes[slot + 100] ^= 1; // body changed: CRC catches it
    assert_eq!(boot(flip, &pin), Err("Crc".into()));
    let mut forged = good.clone(); // body changed and CRC repaired: only the pin catches it
    forged.bytes[slot + 100] ^= 1;
    let crc = formats::crc16(0, &forged.bytes[slot..end - 8]);
    forged.bytes[end - 4..end - 2].copy_from_slice(&crc.to_le_bytes());
    assert_eq!(boot(forged, &pin), Err("Digest".into()));
    for (at, name) in [(end - 8, "magic"), (end - 2, "board"), (end - 1, "format")] {
        let mut bad = good.clone();
        bad.bytes[at] ^= 0x10;
        assert_eq!(boot(bad, &pin), Err("Trailer".into()), "{name}");
    }
    let mut blank = good.clone(); // erased slot
    blank.bytes[slot..slot + SLOT_SIZE as usize].fill(0xff);
    assert_eq!(boot(blank, &pin), Err("Trailer".into()));
    for len in [0, 15, SLOT_SIZE + 1] {
        let p = Pin { len, sha256: pin.sha256 };
        assert!(boot(good.clone(), &p).is_err(), "pin len {len}");
    }
    let mut damaged_mb = good.clone();
    damaged_mb.bytes[100] ^= 1;
    assert!(boot(damaged_mb, &pin).is_err());
}

#[test]
fn flasher_cannot_reach_the_slot_so_mb_can_always_reload_it() {
    // Every power-cut and fault run reboots through the real loader; here the guard itself.
    let mut dev = Device::power_on(initial_nor()).unwrap();
    let before = dev.nor().bytes.clone();
    let mut g = Guard::new(dev.shared.clone(), Policy::SLEEP3);
    for at in [SLOT, SLOT + 0x1000, SLOT + SLOT_SIZE - 0x1000] {
        assert!(!g.erase(at));
        g.restart();
        assert!(!g.program(at, &[0; 16]));
        g.restart();
    }
    assert_eq!(dev.nor().bytes, before);
    let again = Device::power_on(dev.power_loss()).unwrap();
    assert_eq!(again.ram, app_file());
}

#[test]
fn config_sector_survives_uploads_and_is_read_by_the_flasher() {
    let pkg = fixture("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    assert_eq!(dev.config, Some(expected_config()));
    assert_eq!(dev.upload(&pkg), Ok(true));
    assert_config_sector_untouched(&dev.nor());
    assert!(dev.nor().touched.iter().all(|&(at, n)| at + n <= config::AT as usize));
    // Reboot after the write: MB still loads the app with the trailing record, config intact.
    let dev = Device::power_on(dev.power_loss()).unwrap();
    assert_eq!(dev.ram, app_file());
    assert_eq!(dev.config, Some(expected_config()));
}

#[test]
fn corrupt_config_record_falls_back_and_everything_else_still_works() {
    let pkg = fixture("");
    let at = config::AT as usize;
    let seal = |s: &mut Vec<u8>| {
        let crc = crc32(&s[..109]).to_le_bytes();
        s[109..113].copy_from_slice(&crc);
    };
    let mut cases: Vec<(String, Vec<u8>)> = vec![("erased".into(), vec![0xff; 4096])];
    for pos in [0, 7, 8, 9, 10, 11, 12, 44, 45, 108, 109, 112] {
        let mut s = config_sector(SSID, PASS);
        s[pos] ^= 1;
        cases.push((format!("bit flip at {pos}"), s));
    }
    for (name, edit) in [("version 2", (8usize, 2u8)), ("empty ssid", (9, 0)), ("long ssid", (9, 33)),
                         ("short password", (10, 7)), ("reserved set", (11, 1)),
                         ("control char in ssid", (12, 7))] {
        let mut s = config_sector(SSID, PASS);
        s[edit.0] = edit.1;
        seal(&mut s); // valid CRC, invalid content
        cases.push((name.into(), s));
    }
    for (name, sector) in cases {
        let mut n = initial_nor();
        n.bytes[at..at + 4096].copy_from_slice(&sector);
        let mut dev = Device::power_on(n).expect(&name); // MB load is unaffected
        assert_eq!(dev.ram, app_file(), "{name}");
        assert_eq!(dev.config, None, "{name}: corrupt record accepted");
        assert_eq!(dev.upload(&pkg), Ok(true), "{name}");
        assert_eq!(&dev.nor().bytes[at..at + 4096], &sector[..], "{name}: sector touched");
    }
}

#[test]
fn open_network_record_is_valid_and_host_tool_slot_matches_the_sim() {
    // Host tool cross-check: its whole-slot image equals the NOR's slot window byte for byte.
    let dir = std::env::temp_dir().join(format!("e2ecfg{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let (txt, app, out) = (dir.join("fake.txt"), dir.join("app.bin"), dir.join("slot.bin"));
    std::fs::write(&txt, format!("ssid={SSID}\npassword={PASS}\n")).unwrap();
    std::fs::write(&app, app_file()).unwrap();
    let st = Command::new("python3").args(["-B", "wifi/m79-flasher/wifi_config.py"])
        .arg(&txt).arg("--app").arg(&app).arg("--out").arg(&out).status().unwrap();
    assert!(st.success());
    let tool = std::fs::read(&out).unwrap();
    std::fs::remove_dir_all(&dir).unwrap();
    let slot = SLOT as usize;
    assert_eq!(tool, initial_nor().bytes[slot..slot + SLOT_SIZE as usize]);
    // An open network (empty password) parses; the record is otherwise the same shape.
    let mut n = initial_nor();
    n.bytes[config::AT as usize..config::AT as usize + 4096].copy_from_slice(&config_sector("Cafe", ""));
    assert!(read_config(&n).is_some());
}

#[test]
fn session_key_comes_from_the_rng_and_a_dead_rng_is_refused() {
    let mut out = [0u8; 8];
    let mut n = 0x1234_5678u32;
    assert!(session_key::fill(|| { n = n.wrapping_mul(1664525).wrapping_add(1013904223); n }, &mut out));
    assert!(out.iter().all(|c| c.is_ascii_alphanumeric() || *c == b'-' || *c == b'_'));
    assert_ne!(&out, b"00000000");
    assert!(!session_key::fill(|| 0, &mut out));
    assert!(!session_key::fill(|| 0xdead_beef, &mut out));
}

#[test]
fn real_layout_package_installs_and_only_the_window_changes() {
    let pkg = real("");
    assert_eq!(pkg.len(), 616_895, "real Sleep 3 container size");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    assert_eq!(dev.upload(&pkg), Ok(true));
    assert_outside_untouched(&dev.nor(), &before.bytes);
    assert_eq!(dev.nor().bytes, expected_after(&before.bytes)); // ota.bin never reaches flash
    assert_eq!(dev.config, Some(expected_config()));
}

#[test]
fn real_layout_defects_are_rejected_with_no_flash_access() {
    let good = real("");
    let before = initial_nor();
    let mut dev = Device::power_on(before.clone()).unwrap();
    for case in ["ota-type", "ota-offset", "ota-zero", "ota-huge", "ota-alloc", "ota-name", "ota-crc",
                 "flash-alloc", "three", "total-long", "total-short", "head-junk", "head-fields",
                 "pad-junk", "extra", "truncated", "id-none", "id-long", "id-board", "id-family",
                 "id-alpha", "id-gap"] {
        let bad = real(case);
        assert!(dev.upload(&bad).is_err(), "{case} was accepted");
        assert_ne!(dev.post("/sector/1/0", &good[FIRST..FIRST + 4096]).0, 200, "{case}: stale plan");
        assert!(dev.nor().touched.is_empty(), "{case} touched flash");
        assert_eq!(dev.nor().bytes, before.bytes, "{case}");
    }
    // A bad ota.bin byte arrives after the sectors' check: the preflight must still catch it.
    let mut late = good.clone();
    let n = late.len();
    late[n - 1] ^= 1;
    assert!(dev.upload(&late).is_err());
    assert!(dev.nor().touched.is_empty());
    assert_eq!(dev.upload(&good), Ok(true));
}

#[test]
fn real_layout_power_loss_is_recoverable_by_reupload() {
    let pkg = real("");
    let before = initial_nor();
    let want = expected_after(&before.bytes);
    for sector in [0u32, 70, 142] {
        for k in [0u32, 1, 8, 16] {
            power_cut_then_recover(&pkg, sector * 17 + k, &want, &before);
        }
    }
}

#[test]
fn switching_between_container_layouts_needs_no_reboot() {
    // The phase3 layout and the real one carry the same app: the second upload is a no-op.
    let (old, new) = (fixture(""), real(""));
    let mut dev = Device::power_on(initial_nor()).unwrap();
    assert_eq!(dev.upload(&old), Ok(true));
    let ops = dev.nor().ops;
    assert_eq!(dev.upload(&new), Ok(true));
    assert_eq!(dev.nor().ops, ops);
}
