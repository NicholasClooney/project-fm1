// SPDX-License-Identifier: MIT
//! Host tests for the keep variants (M81): placement lookup and refusal, the self-write after the
//! last sector, the reinstall write, and power cuts. The same receiver, guard and phase3 engine
//! as the device, over a raw NOR model. Run from experiments/fm1-ram-portal:
//! `rustc --edition=2024 --test wifi/m79-flasher/tests_keep.rs -o scratch/tk && scratch/tk --test-threads=1`
#[path = "engine.rs"]
#[allow(dead_code)]
mod install;
#[path = "../phase3/upload.rs"]
#[allow(dead_code)]
mod upload;
#[path = "../phase35/receiver.rs"]
#[allow(dead_code)]
mod probe_receiver;
#[path = "../phase2/wire.rs"]
#[allow(dead_code)]
mod wire;
#[path = "guard.keep.rs"]
#[allow(dead_code)]
mod guard;
#[allow(dead_code)]
mod config;
#[allow(dead_code)]
mod session_key;
#[allow(dead_code)]
mod keep;
#[path = "receiver.keep.rs"]
#[allow(dead_code)]
mod receiver;

use guard::{Audited, Backend, DryRun, Guard, Policy};
use install::Media;
use keep::{RamImage, Source, Why};
use receiver::Flasher;
use std::process::{Command, Stdio};
use std::sync::Mutex;
use std::io::Write;

// ---- the test's placement table and image ----

mod keep_table {
    use std::sync::Mutex;
    pub static PLACED: Mutex<Option<([u8; 32], u32)>> = Mutex::new(None);
    pub const VARIANT: u8 = 0;
    pub const SECTORS: u32 = 31;
    pub const SLOT: u32 = 0xbd000;
    pub static SLOTS: [u32; 1] = [SLOT];
    pub fn lookup(sha: &[u8; 32]) -> Option<u32> {
        PLACED.lock().unwrap().filter(|(s, _)| s == sha).map(|(_, slot)| slot)
    }
    pub fn is_slot(slot: u32) -> bool {
        slot == SLOT
    }
}

mod keep_env {
    use super::*;
    pub static RAM: Mutex<Option<&'static [u8]>> = Mutex::new(None);
    pub static CONFIG: Mutex<Option<[u8; config::LEN]>> = Mutex::new(None);
    /// As the device's: the pristine `.data` comes from the FIXUP array inside the image.
    pub fn source() -> RamImage<'static, 2> {
        let mem = RAM.lock().unwrap().expect("no image");
        let f = &mem[FIXUP_AT..FIXUP_AT + 280];
        assert_eq!(&f[..9], b"FM1-FIXUP");
        let at = u32::from_le_bytes(f[16..20].try_into().unwrap()) as usize;
        let len = u32::from_le_bytes(f[20..24].try_into().unwrap()) as usize;
        let split = REQUEST_AT - at;
        let after = split + keep::REQUEST_LEN;
        RamImage { mem, fixes: [(at, &f[24..24 + split]), (at + after, &f[24 + after..24 + len])], request: REQUEST_AT }
    }
    pub fn config() -> Option<[u8; config::LEN]> {
        *CONFIG.lock().unwrap()
    }
}
use keep_env::RAM;

mod mode {
    use super::*;
    pub type Chosen = Guard<Raw>;
    pub const fn media() -> Guard<Raw> {
        Guard::new(Raw::empty(), Policy::SLEEP3)
    }
    pub fn chip_ok() -> bool {
        true
    }
}

const BODY: usize = 20_000;
const SEAL_AT: usize = 200;
const FIXUP_AT: usize = 1000;
const DATA_AT: usize = 1380;
const DATA_LEN: usize = 180;
const REQUEST_AT: usize = 1400;

/// A synthetic flasher file, sealed by keep_seal.py: the pristine bytes MB would pin.
fn pristine() -> Vec<u8> {
    let mut b: Vec<u8> = (0..BODY).map(|i| (i * 7 + 3) as u8).collect();
    b[SEAL_AT..SEAL_AT + 8].copy_from_slice(b"FM1-SEAL");
    b[SEAL_AT + 8..SEAL_AT + 12].fill(0);
    b[FIXUP_AT..FIXUP_AT + 280].fill(0);
    b[FIXUP_AT..FIXUP_AT + 9].copy_from_slice(b"FM1-FIXUP");
    // `.data`: nonzero start values the app changes, with the request tag and its zero record inside.
    for i in DATA_AT..DATA_AT + DATA_LEN {
        b[i] = (i * 5 + 1) as u8;
    }
    b[REQUEST_AT..REQUEST_AT + 16].copy_from_slice(&keep::TAG);
    b[REQUEST_AT + 16..REQUEST_AT + 32].fill(0);
    let dir = std::path::Path::new("scratch");
    std::fs::create_dir_all(dir).unwrap();
    let (inp, out) = (dir.join(format!("keep-in-{}.app", std::process::id())), dir.join(format!("keep-out-{}.app", std::process::id())));
    let mut f = b;
    f.extend_from_slice(b"APP1");
    f.extend_from_slice(&xmodem(&f[..BODY]).to_le_bytes());
    f.extend_from_slice(&[1, 1]);
    std::fs::write(&inp, &f).unwrap();
    let s = Command::new("python3").arg("-B").arg(file!().replace("tests_keep.rs", "keep_seal.py")).arg(&inp).arg(&out)
        .arg("--data").arg(format!("{DATA_AT}:{DATA_LEN}")).output().unwrap();
    assert!(s.status.success(), "{}", String::from_utf8_lossy(&s.stderr));
    let sealed = std::fs::read(&out).unwrap();
    let _ = (std::fs::remove_file(inp), std::fs::remove_file(out));
    sealed
}

fn xmodem(d: &[u8]) -> u16 {
    keep::crc16(0, d)
}

/// What the running app has in RAM: the file body with the app's own changes to `.data`, and a phone's request.
fn running(file: &[u8], request: Option<[u8; 16]>) -> Vec<u8> {
    let mut m = file[..BODY].to_vec();
    m[DATA_AT..DATA_AT + 4].copy_from_slice(&[24 + 36, 0, 0, 0]); // the clock
    m[DATA_AT + 40..DATA_AT + 48].copy_from_slice(b"AbCd-_12"); // the session key
    m[DATA_AT + 100..DATA_AT + 130].fill(0); // the Wi-Fi record, consumed
    m[DATA_AT + 170..DATA_AT + 180].fill(0x99);
    if let Some(r) = request {
        m[REQUEST_AT + 16..REQUEST_AT + 32].copy_from_slice(&r);
    }
    m
}

fn load(mem: Vec<u8>) {
    *RAM.lock().unwrap() = Some(Box::leak(mem.into_boxed_slice()));
}

fn request(slot: u32, sectors: u8, variant: u8) -> [u8; 16] {
    let mut r = [0u8; 16];
    r[..4].copy_from_slice(&slot.to_le_bytes());
    r[4] = sectors;
    r[5] = variant;
    let mut t = keep::TAG.to_vec();
    t.extend_from_slice(&r[..8]);
    r[8..12].copy_from_slice(&config::crc32(&t).to_le_bytes());
    r
}

// ---- NOR model (as tests.rs) ----

#[derive(Debug, PartialEq, Clone, Copy)]
enum Op {
    Erase(u32),
    Program(u32, usize),
}

#[derive(Clone)]
struct Raw {
    bytes: Vec<u8>,
    log: Vec<Op>,
    budget: Option<usize>,
}
impl Raw {
    const fn empty() -> Self {
        Self { bytes: Vec::new(), log: Vec::new(), budget: None }
    }
    fn filled() -> Self {
        Self { bytes: vec![0xa5; 1 << 20], log: Vec::new(), budget: None }
    }
    fn spend(&mut self) -> bool {
        match &mut self.budget {
            Some(0) => false,
            Some(n) => {
                *n -= 1;
                true
            }
            None => true,
        }
    }
}
impl Media for Raw {
    fn erase(&mut self, at: u32) -> bool {
        self.log.push(Op::Erase(at));
        if !self.spend() {
            self.bytes[at as usize..at as usize + 2048].fill(0xff);
            return false;
        }
        self.bytes[at as usize..at as usize + 4096].fill(0xff);
        true
    }
    fn program(&mut self, at: u32, data: &[u8]) -> bool {
        self.log.push(Op::Program(at, data.len()));
        if !self.spend() {
            return false;
        }
        let page = &mut self.bytes[at as usize..at as usize + data.len()];
        if page.iter().zip(data).any(|(&o, &n)| o & n != n) {
            return false;
        }
        page.copy_from_slice(data);
        true
    }
    fn read(&mut self, at: u32, out: &mut [u8]) -> bool {
        out.copy_from_slice(&self.bytes[at as usize..at as usize + out.len()]);
        true
    }
}
impl Backend for Raw {
    const DRY: bool = false;
}

fn fixture(case: &str) -> Vec<u8> {
    let path = file!().replace("m79-flasher/tests_keep.rs", "phase3/fixture.py");
    let out = Command::new("python3").arg(path).arg(case).output().unwrap();
    assert!(out.status.success());
    out.stdout
}

const KEY: &[u8; 8] = b"TEST_123";
const FIRST: usize = 0x4414;
const COUNT: usize = 143;
const SLOT: u32 = keep_table::SLOT;
const SECTORS: u32 = keep_table::SECTORS;

fn head(path: &str, len: usize, extra: &str) -> Vec<u8> {
    format!("POST {path} HTTP/1.1\r\nContent-Length: {len}\r\nX-FM1: TEST_123\r\n{extra}\r\n").into_bytes()
}

fn post<M: guard::Keepable>(r: &mut Flasher<M>, path: &str, body: &[u8], extra: &str) -> Result<String, u16> {
    r.start(&head(path, body.len(), extra), KEY)?;
    for chunk in body.chunks(1500) {
        r.feed(chunk)?;
    }
    let mut out = [0u8; 64];
    let n = r.finish(&mut out)?;
    let s = String::from_utf8(out[..n].to_vec()).unwrap();
    assert!(s.len() <= 64, "reply over the 64 B slot: {s}");
    Ok(s)
}

fn number(json: &str, field: &str) -> usize {
    let at = json.find(&format!("\"{field}\":")).unwrap() + field.len() + 3;
    json[at..].split(|c: char| !c.is_ascii_digit()).next().unwrap().parse().unwrap()
}

fn upload<M: guard::Keepable>(r: &mut Flasher<M>, file: &[u8], extra: &str) -> Result<(String, String), u16> {
    let plan = post(r, "/check", file, extra)?;
    let id = number(&plan, "id");
    let mut last = String::new();
    for i in 0..COUNT {
        let at = FIRST + i * 4096;
        last = post(r, &format!("/sector/{id}/{i}"), &file[at..at + 4096], "")?;
    }
    Ok((plan, last))
}

fn write_flasher(raw: Raw) -> Flasher<Guard<Raw>> {
    Flasher::with(Guard::new(raw, Policy::SLEEP3))
}
fn dry_flasher(raw: Raw) -> Flasher<Guard<DryRun<Raw>>> {
    Flasher::with(Guard::new(DryRun::new(raw), Policy::SLEEP3))
}

fn sha(data: &[u8]) -> [u8; 32] {
    let mut s = keep::Sha256::new();
    for c in data.chunks(777) {
        s.update(c);
    }
    s.finish()
}

fn place(file: &[u8], slot: u32) {
    *keep_table::PLACED.lock().unwrap() = Some((sha(file), slot));
}
fn unplace() {
    *keep_table::PLACED.lock().unwrap() = None;
}

/// The slot as MB would read it: the file, with the config tail after it.
fn slot_bytes(raw: &Raw, len: usize) -> &[u8] {
    &raw.bytes[SLOT as usize..SLOT as usize + len]
}

fn cfg_record() -> [u8; config::LEN] {
    let mut r = [0u8; config::LEN];
    r[..8].copy_from_slice(b"FM1WCFG1");
    r[8] = 1;
    r[9] = 4;
    r[10] = 8;
    r[12..16].copy_from_slice(b"home");
    r[45..53].copy_from_slice(b"password");
    let crc = config::crc32(&r[..109]);
    r[109..].copy_from_slice(&crc.to_le_bytes());
    assert!(config::parse(&r).is_some());
    r
}

fn test_lock() -> std::sync::MutexGuard<'static, ()> {
    static L: Mutex<()> = Mutex::new(());
    L.lock().unwrap_or_else(|e| e.into_inner())
}

// ---- unit tests ----

#[test]
fn sha256_matches_known_vectors_and_python() {
    let hex = |d: [u8; 32]| d.iter().map(|b| format!("{b:02x}")).collect::<String>();
    assert_eq!(hex(sha(b"")), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    assert_eq!(hex(sha(b"abc")), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    let two = b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
    assert_eq!(hex(sha(two)), "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
    // Padding edges and the real package size class against Python's hashlib.
    for n in [55usize, 56, 63, 64, 65, 119, 120, 128, 616_895] {
        let data: Vec<u8> = (0..n).map(|i| (i * 31 + n) as u8).collect();
        let mut p = Command::new("python3")
            .args(["-c", "import hashlib,sys;print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())"])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        p.stdin.take().unwrap().write_all(&data).unwrap();
        let out = p.wait_with_output().unwrap();
        assert_eq!(hex(sha(&data)), String::from_utf8(out.stdout).unwrap().trim(), "{n}");
    }
}

#[test]
fn crc16_is_xmodem() {
    assert_eq!(keep::crc16(0, b"123456789"), 0x31c3);
}

#[test]
fn request_records() {
    let mut raw = [0u8; 32];
    raw[..16].copy_from_slice(&keep::TAG);
    assert_eq!(keep::parse_request(&raw), None, "all zero is no request");
    raw[16..].copy_from_slice(&request(0xbd000, 31, 0));
    assert_eq!(keep::parse_request(&raw), Some(keep::Request { slot: 0xbd000, sectors: 31, variant: 0 }));
    let good = raw;
    for (at, v) in [(16, 1u8), (20, 14), (21, 1), (22, 1), (23, 1), (24, 1), (28, 1), (31, 1)] {
        let mut bad = good;
        bad[at] ^= v;
        assert_eq!(keep::parse_request(&bad), None, "byte {at}");
    }
    let mut no_tag = good;
    no_tag[0] ^= 1;
    assert_eq!(keep::parse_request(&no_tag), None);
}

// ---- the self-write ----

#[test]
fn reinstall_writes_exactly_the_pristine_file_and_the_pin_matches() {
    let _g = test_lock();
    let file = pristine();
    load(running(&file, Some(request(SLOT, 31, 0))));
    let mut nor = Raw::filled();
    let mut buf = [0u8; 4096];
    let src = keep_env::source();
    assert_eq!(keep::write_self(&src, SLOT, SECTORS, None, &mut nor, &mut buf), Ok(()));
    // The slot holds MB's file: same bytes, so the same SHA-256 (the pin) and the sealed trailer.
    assert_eq!(slot_bytes(&nor, file.len()), &file[..]);
    assert_eq!(sha(slot_bytes(&nor, file.len())), sha(&file));
    // Everything else in the extent is erased, the rest of the chip untouched.
    assert!(nor.bytes[SLOT as usize + file.len()..(SLOT + SECTORS * 4096) as usize].iter().all(|&b| b == 0xff));
    assert!(nor.bytes[..SLOT as usize].iter().all(|&b| b == 0xa5));
    assert!(nor.bytes[(SLOT + SECTORS * 4096) as usize..].iter().all(|&b| b == 0xa5));
    // A second run writes nothing.
    let before = nor.log.len();
    assert_eq!(keep::write_self(&src, SLOT, SECTORS, None, &mut nor, &mut buf), Ok(()));
    assert_eq!(nor.log.len(), before);
}

#[test]
fn the_config_record_goes_to_the_tail_of_the_extent() {
    let _g = test_lock();
    let file = pristine();
    load(running(&file, None));
    let mut nor = Raw::filled();
    let mut buf = [0u8; 4096];
    let cfg = cfg_record();
    assert_eq!(keep::write_self(&keep_env::source(), SLOT, SECTORS, Some(&cfg), &mut nor, &mut buf), Ok(()));
    assert_eq!(slot_bytes(&nor, file.len()), &file[..]);
    let at = keep::config_at(SLOT, SECTORS) as usize;
    assert_eq!(at, (SLOT + SECTORS * 4096 - 128) as usize);
    assert_eq!(&nor.bytes[at..at + config::LEN], &cfg);
    let found = keep::find_config(|a, o| { o.copy_from_slice(&nor.bytes[a as usize..a as usize + o.len()]); true }, &[SLOT], SECTORS);
    assert_eq!(found, Some(cfg));
    assert_eq!(keep::find_config(|_, o| { o.fill(0xff); true }, &[SLOT], SECTORS), None);
}

#[test]
fn an_image_that_is_not_clean_writes_nothing() {
    let _g = test_lock();
    let file = pristine();
    let mut buf = [0u8; 4096];
    for poke in [100usize, SEAL_AT + 9, FIXUP_AT + 30, FIXUP_AT + 100, FIXUP_AT + 280, 19_999] {
        let mut m = running(&file, None);
        m[poke] ^= 0x10;
        load(m);
        let mut nor = Raw::filled();
        assert_eq!(keep::write_self(&keep_env::source(), SLOT, SECTORS, None, &mut nor, &mut buf), Err(Why::Image), "{poke}");
        assert!(nor.log.is_empty(), "{poke}");
    }
    // A byte outside `.data` that changed at run time is not restored: refused, not copied to flash.
    let mut m = running(&file, None);
    m[DATA_AT + DATA_LEN + 1] ^= 1;
    load(m);
    let mut nor = Raw::filled();
    assert_eq!(keep::write_self(&keep_env::source(), SLOT, SECTORS, None, &mut nor, &mut buf), Err(Why::Image));
}

#[test]
fn slot_must_fit_the_file_and_the_tail() {
    let _g = test_lock();
    let file = pristine();
    load(running(&file, None));
    let mut buf = [0u8; 4096];
    let mut nor = Raw::filled();
    let src = keep_env::source();
    // 20,008 B needs 5 sectors; with the tail 128 B more still fits in 5.
    assert_eq!(keep::write_self(&src, SLOT, 4, None, &mut nor, &mut buf), Err(Why::Slot));
    assert_eq!(keep::write_self(&src, SLOT + 1, 5, None, &mut nor, &mut buf), Err(Why::Slot));
    assert_eq!(keep::write_self(&src, SLOT, 0, None, &mut nor, &mut buf), Err(Why::Slot));
    assert!(nor.log.is_empty());
    assert_eq!(keep::write_self(&src, SLOT, 5, Some(&cfg_record()), &mut nor, &mut buf), Ok(()));
}

#[test]
fn a_power_cut_never_leaves_a_file_that_passes_the_pin() {
    let _g = test_lock();
    let file = pristine();
    load(running(&file, None));
    let pin = sha(&file);
    let mut buf = [0u8; 4096];
    let mut probe = Raw::filled();
    keep::write_self(&keep_env::source(), SLOT, SECTORS, Some(&cfg_record()), &mut probe, &mut buf).unwrap();
    let ops = probe.log.len();
    // The file is whole once its last page is programmed; only the config tail follows.
    let file_end = SLOT + file.len() as u32;
    let whole = 1 + probe.log.iter().rposition(|op| matches!(*op, Op::Program(a, _) if a < file_end)).unwrap();
    for cut in 0..ops {
        let mut nor = Raw::filled();
        nor.budget = Some(cut);
        assert!(keep::write_self(&keep_env::source(), SLOT, SECTORS, Some(&cfg_record()), &mut nor, &mut buf).is_err(), "{cut}");
        if cut < whole {
            assert_ne!(sha(slot_bytes(&nor, file.len())), pin, "cut {cut}: a partial file passes the pin");
        }
        nor.budget = None;
        keep::write_self(&keep_env::source(), SLOT, SECTORS, Some(&cfg_record()), &mut nor, &mut buf).unwrap();
        assert_eq!(sha(slot_bytes(&nor, file.len())), pin, "cut {cut}: repeat does not repair");
    }
}

// ---- through the receiver ----

#[test]
fn placed_firmware_keeps_the_flasher_after_the_last_sector() {
    let _g = test_lock();
    let pkg = fixture("");
    let file = pristine();
    load(running(&file, None));
    place(&pkg, SLOT);
    let mut r = write_flasher(Raw::filled());
    let (plan, last) = upload(&mut r, &pkg, "").unwrap();
    assert!(plan.ends_with(",\"dry\":false,\"keep\":1}"), "{plan}");
    assert!(last.starts_with("{\"done\":true,\"dry\":false,\"erased\":143,\"denied\":0,\"kept\":1}"), "{last}");
    let chip = r.media().inner();
    assert_eq!(slot_bytes(chip, file.len()), &file[..]);
    let oracle = fixture("oracle");
    assert_eq!(&chip.bytes[0x4000..0x93000], &oracle[0x4000..0x93000]);
    // Only the firmware range and the new extent were ever touched.
    for op in &chip.log {
        let at = match *op { Op::Erase(a) | Op::Program(a, _) => a };
        assert!((0x4000..0x93000).contains(&at) || (SLOT..SLOT + SECTORS * 4096).contains(&at), "{op:?}");
    }
    assert!(chip.bytes[..0x4000].iter().all(|&b| b == 0xa5));
}

#[test]
fn a_version_without_a_placement_is_refused_unless_loss_is_accepted() {
    let _g = test_lock();
    let pkg = fixture("");
    load(running(&pristine(), None));
    unplace();
    let mut r = write_flasher(Raw::filled());
    assert_eq!(post(&mut r, "/check", &pkg, ""), Err(409));
    assert_eq!(post(&mut r, "/check", &pkg, "X-FM1-Keep: nothing\r\n"), Err(409));
    assert!(post(&mut r, "/sector/1/0", &pkg[FIRST..FIRST + 4096], "").is_err(), "no plan after a refusal");
    assert!(r.media().inner().log.is_empty());
    // Accepted: the upload runs, and nothing goes to any slot.
    let (plan, last) = upload(&mut r, &pkg, "x-fm1-keep: LOSE\r\n").unwrap();
    assert!(plan.ends_with(",\"keep\":0}"), "{plan}");
    assert!(last.ends_with(",\"kept\":0}"), "{last}");
    assert!(r.media().inner().bytes[SLOT as usize..SLOT as usize + 4096].iter().all(|&b| b == 0xa5));
    // The flag is per check: the next one without it is refused again.
    assert_eq!(post(&mut r, "/check", &pkg, ""), Err(409));
}

#[test]
fn another_hash_is_not_placed() {
    let _g = test_lock();
    let pkg = fixture("");
    load(running(&pristine(), None));
    place(&pkg, SLOT);
    let mut other = pkg.clone();
    // Flip a byte in the ota-free padding area? The package must still validate, so use the placement instead.
    *keep_table::PLACED.lock().unwrap() = Some(([7; 32], SLOT));
    let mut r = write_flasher(Raw::filled());
    assert_eq!(post(&mut r, "/check", &pkg, ""), Err(409));
    other.clear();
}

#[test]
fn a_dry_run_reports_keep_and_writes_nothing() {
    let _g = test_lock();
    let pkg = fixture("");
    load(running(&pristine(), None));
    place(&pkg, SLOT);
    let mut r = dry_flasher(Raw::filled());
    let (plan, last) = upload(&mut r, &pkg, "").unwrap();
    assert!(plan.ends_with(",\"dry\":true,\"keep\":1}"), "{plan}");
    assert!(last.contains("\"dry\":true") && last.ends_with(",\"kept\":1}"), "{last}");
    assert!(r.media().inner().chip().log.is_empty());
}

#[test]
fn a_placement_inside_the_firmware_range_is_refused_by_the_guard() {
    let _g = test_lock();
    let pkg = fixture("");
    load(running(&pristine(), None));
    for slot in [0x90000u32, 0x2000, 0xfe000] {
        place(&pkg, slot);
        let mut r = write_flasher(Raw::filled());
        let (_, last) = upload(&mut r, &pkg, "").unwrap();
        assert!(last.ends_with(",\"kept\":3}"), "{slot:#x}: {last}");
        let chip = r.media().inner();
        assert_eq!(&chip.bytes[..0x4000], &Raw::filled().bytes[..0x4000]);
        assert!(chip.bytes[0xfe000..].iter().all(|&b| b == 0xa5));
    }
}

#[test]
fn a_failed_self_write_is_reported_and_the_firmware_is_complete() {
    let _g = test_lock();
    let pkg = fixture("");
    let file = pristine();
    load(running(&file, None));
    place(&pkg, SLOT);
    let mut probe = write_flasher(Raw::filled());
    unplace();
    upload(&mut probe, &pkg, "x-fm1-keep: lose\r\n").unwrap();
    let firmware_ops = probe.media().inner().log.len();
    place(&pkg, SLOT);
    for extra in [0usize, 1, 2, 17] {
        let mut raw = Raw::filled();
        raw.budget = Some(firmware_ops + extra);
        let mut r = write_flasher(raw);
        let (_, last) = upload(&mut r, &pkg, "").unwrap();
        assert!(last.ends_with(",\"kept\":2}"), "{extra}: {last}");
        assert_eq!(&r.media().inner().bytes[0x4000..0x93000], &fixture("oracle")[0x4000..0x93000]);
        assert_ne!(sha(slot_bytes(r.media().inner(), file.len())), sha(&file));
    }
}

#[test]
fn an_unclean_image_is_reported_as_3_and_nothing_is_written_to_the_slot() {
    let _g = test_lock();
    let pkg = fixture("");
    let mut m = running(&pristine(), None);
    m[1234] ^= 1;
    load(m);
    place(&pkg, SLOT);
    let mut r = write_flasher(Raw::filled());
    let (_, last) = upload(&mut r, &pkg, "").unwrap();
    assert!(last.ends_with(",\"kept\":3}"), "{last}");
    assert!(r.media().inner().bytes[SLOT as usize..(SLOT + SECTORS * 4096) as usize].iter().all(|&b| b == 0xa5));
}
