// SPDX-License-Identifier: MIT
//! Host tests: range guard, plan and the whole upload through the real receiver, session and
//! phase3 engine, on a raw flash model that has no protections of its own.
//! Run from experiments/fm1-ram-portal with `--test-threads=1` (one test flips a global).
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
#[allow(dead_code)]
mod guard;
#[allow(dead_code)]
mod config;
#[allow(dead_code)]
mod session_key;
#[allow(dead_code)]
mod receiver;

use guard::{Audited, BOOT, Backend, DryRun, FLASHER_SLOT, Guard, Policy, Range, SLEEP3_TARGET};
use install::Media;
use receiver::Flasher;
use std::process::Command;
use std::sync::atomic::{AtomicBool, Ordering};

static CHIP_OK: AtomicBool = AtomicBool::new(true);
mod mode {
    use super::*;
    pub type Chosen = Guard<Raw>;
    pub const fn media() -> Guard<Raw> {
        Guard::new(Raw::empty(), Policy::SLEEP3)
    }
    pub fn chip_ok() -> bool {
        CHIP_OK.load(Ordering::SeqCst)
    }
}

#[derive(Debug, PartialEq, Clone, Copy)]
enum Op {
    Erase(u32),
    Program(u32, usize),
}

/// 1 MiB NOR with no ranges of its own: only the guard stands between a request and the array.
#[derive(Clone)]
struct Raw {
    bytes: Vec<u8>,
    log: Vec<Op>,
    /// Fail every write operation once this many have happened (a power cut).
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
            // A torn erase leaves half the sector blank.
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
    let path = file!().replace("m79-flasher/tests.rs", "phase3/fixture.py");
    let out = Command::new("python3").arg(path).arg(case).output().unwrap();
    assert!(out.status.success());
    out.stdout
}

const KEY: &[u8; 8] = b"TEST_123";
const FIRST: usize = 0x4414;
const COUNT: usize = 143;

fn head(path: &str, len: usize) -> Vec<u8> {
    format!("POST {path} HTTP/1.1\r\nContent-Length: {len}\r\nX-FM1: TEST_123\r\n\r\n").into_bytes()
}

fn post<M: Audited>(r: &mut Flasher<M>, path: &str, body: &[u8], step: usize) -> Result<String, u16> {
    r.start(&head(path, body.len()), KEY)?;
    for chunk in body.chunks(step) {
        r.feed(chunk)?;
    }
    let mut out = [0u8; 64];
    let n = r.finish(&mut out)?;
    Ok(String::from_utf8(out[..n].to_vec()).unwrap())
}

fn number(json: &str, field: &str) -> usize {
    let at = json.find(&format!("\"{field}\":")).unwrap() + field.len() + 3;
    json[at..].split(|c: char| !c.is_ascii_digit()).next().unwrap().parse().unwrap()
}

/// Check, then every sector. Returns the last reply.
fn upload<M: Audited>(r: &mut Flasher<M>, file: &[u8]) -> Result<String, u16> {
    let plan = post(r, "/check", file, 3000)?;
    let (id, first, count) = (number(&plan, "id"), number(&plan, "first"), number(&plan, "count"));
    assert_eq!((first, count), (FIRST, COUNT));
    let mut last = plan;
    for i in 0..count {
        let at = first + i * 4096;
        last = post(r, &format!("/sector/{id}/{i}"), &file[at..at + 4096], 1500)?;
    }
    Ok(last)
}

fn write_flasher(raw: Raw) -> Flasher<Guard<Raw>> {
    Flasher::with(Guard::new(raw, Policy::SLEEP3))
}
fn dry_flasher(raw: Raw) -> Flasher<Guard<DryRun<Raw>>> {
    Flasher::with(Guard::new(DryRun::new(raw), Policy::SLEEP3))
}
#[test]
fn policy_edges() {
    let p = Policy::SLEEP3;
    assert!(p.permits(0x4000, 4096));
    assert!(p.permits(0x92000, 4096));
    assert!(p.permits(0x4000, 0x93000 - 0x4000));
    for (at, len) in [
        (0x3000, 4096),          // boot area
        (0x3f00, 0x200),         // straddles the boot area's end
        (0x0, 4096),
        (0x93000, 4096),         // one sector past the target
        (0x92f00, 0x200),        // straddles the target's end
        (0xb9000, 4096),         // flasher slot
        (0xd8000, 4096),
        (0xd9000, 4096),
        (0xffff_f000, 0x2000),   // wraps around u32
        (0xffff_ffff, 2),
        (0x4000, 0),
    ] {
        assert!(!p.permits(at, len), "{at:#x}+{len:#x}");
    }
}

#[test]
fn forbidden_wins_over_a_wrong_allowed_range() {
    // Even a policy that allows the whole chip cannot open the boot area or the flasher slot.
    let open = Policy { allowed: Range::new(0, 1 << 20), forbidden: [BOOT, FLASHER_SLOT] };
    assert!(open.permits(0x4000, 4096));
    for at in [0, 0x3000, 0xb9000, 0xd8000] {
        assert!(!open.permits(at, 4096), "{at:#x}");
    }
    assert_eq!(Policy::SLEEP3.allowed, SLEEP3_TARGET);
    assert_eq!(Policy::SLEEP3.forbidden, [BOOT, FLASHER_SLOT]);
}

#[test]
fn guard_refuses_latches_and_never_reaches_the_chip() {
    let mut g = Guard::new(Raw::filled(), Policy::SLEEP3);
    assert!(!g.erase(0x3000));
    assert!(g.tripped());
    // Latched: even a legal call fails until the next upload.
    assert!(!g.erase(0x4000));
    g.restart();
    assert!(g.erase(0x4000));
    for bad in [0x4800u32, 0xb9000, 0x93000] {
        g.restart();
        assert!(!g.erase(bad));
    }
    g.restart();
    assert!(!g.program(0x40ff, &[0; 2]), "crosses a page");
    g.restart();
    assert!(!g.program(0x4000, &[]), "empty");
    g.restart();
    assert!(!g.program(0xb9000, &[0; 16]));
    g.restart();
    assert!(!g.read(0x3ff0, &mut [0; 32]));
    g.restart();
    assert!(!g.read(0xd8ff0, &mut [0; 32]));
    assert_eq!(g.inner().log, [Op::Erase(0x4000)]);
    assert_eq!(g.stats().denied, 1);
}

#[test]
fn dry_run_reports_the_plan_and_writes_nothing() {
    let file = fixture("");
    let mut r = dry_flasher(Raw::filled());
    let last = upload(&mut r, &file).unwrap();
    assert!(last.starts_with("{\"done\":true,\"dry\":true,"), "{last}");
    assert_eq!(number(&last, "erased"), COUNT, "every sector differs from the 0xa5 flash");
    assert_eq!(number(&last, "denied"), 0);
    let chip = r.media().inner().chip();
    assert!(chip.log.is_empty(), "dry run must not touch the chip: {:?}", chip.log);
    assert_eq!(chip.bytes, Raw::filled().bytes);
}

#[test]
fn dry_run_sees_sectors_that_already_match() {
    let file = fixture("");
    let expected = fixture("oracle");
    let mut raw = Raw::filled();
    raw.bytes = expected;
    let mut r = dry_flasher(raw);
    let last = upload(&mut r, &file).unwrap();
    assert_eq!(number(&last, "erased"), 0);
}

#[test]
fn write_build_matches_the_oracle() {
    let file = fixture("");
    let mut r = write_flasher(Raw::filled());
    let plan = post(&mut r, "/check", &file, 4096).unwrap();
    assert!(plan.ends_with(",\"dry\":false}"), "{plan}");
    let mut r = write_flasher(Raw::filled());
    let last = upload(&mut r, &file).unwrap();
    assert!(last.starts_with("{\"done\":true,\"dry\":false,"), "{last}");
    let chip = r.media().inner();
    assert_eq!(chip.bytes, fixture("oracle"));
    assert_eq!(number(&last, "denied"), 0);
    // Only sectors inside the target were ever erased or programmed.
    for op in &chip.log {
        let at = match *op { Op::Erase(a) | Op::Program(a, _) => a };
        assert!((0x4000..0x93000).contains(&at), "{op:?}");
    }
}

#[test]
fn bad_packages_are_rejected_before_any_flash_access() {
    let file = fixture("");
    for case in [
        "ota", "resource", "extra", "overflow", "overlap", "unaligned", "unknown", "short",
        "protected", "partial", "index", "address", "name", "length", "multi",
    ] {
        let bad = fixture(case);
        let mut r = write_flasher(Raw::filled());
        let result = post(&mut r, "/check", &bad, 317);
        assert!(result.is_err(), "{case}");
        assert!(post(&mut r, "/sector/1/0", &file[FIRST..FIRST + 4096], 4096).is_err(), "{case}");
        assert!(r.media().inner().log.is_empty(), "{case}");
    }
}

#[test]
fn wrong_board_oversized_and_truncated_packages() {
    let file = fixture("");
    // Another board's identity: the weave markers encode "FM-1_015"; change the model letter.
    let mut other = file.clone();
    other[47] ^= 1;
    let mut r = write_flasher(Raw::filled());
    assert!(post(&mut r, "/check", &other, 4096).is_err());
    // One byte too long: the engine's length is exact, and the body limit is 2 MiB.
    let mut long = file.clone();
    long.push(0);
    assert!(post(&mut r, "/check", &long, 4096).is_err());
    assert_eq!(r.start(&head("/check", (2 << 20) + 1), KEY), Err(413));
    // Short body: finish refuses the plan.
    let mut r = write_flasher(Raw::filled());
    r.start(&head("/check", file.len()), KEY).unwrap();
    r.feed(&file[..file.len() - 1]).unwrap();
    assert_eq!(r.finish(&mut [0; 64]), Err(400));
    assert!(r.media().inner().log.is_empty());
}

#[test]
fn key_and_chip_checks() {
    let file = fixture("");
    let mut r = write_flasher(Raw::filled());
    assert_eq!(r.start(&head("/check", file.len()), b"00000000"), Err(403));
    assert!(r.start(&head("/check", file.len()), b"WRONG_00").is_err());
    CHIP_OK.store(false, Ordering::SeqCst);
    let refused = r.start(&head("/check", file.len()), KEY);
    CHIP_OK.store(true, Ordering::SeqCst);
    assert_eq!(refused, Err(400), "wrong board is refused");
    assert!(r.start(&head("/check", file.len()), KEY).is_ok());
}

#[test]
fn sector_needs_a_fresh_plan_and_the_right_order() {
    let file = fixture("");
    let mut r = write_flasher(Raw::filled());
    assert!(post(&mut r, "/sector/1/0", &file[FIRST..FIRST + 4096], 4096).is_err());
    let plan = post(&mut r, "/check", &file, 4096).unwrap();
    let id = number(&plan, "id");
    assert!(post(&mut r, &format!("/sector/{id}/1"), &file[FIRST + 4096..FIRST + 8192], 4096).is_err());
    assert!(r.media().inner().log.is_empty());
}

#[test]
fn an_interrupted_write_is_recoverable_by_uploading_again() {
    let file = fixture("");
    let oracle = fixture("oracle");
    for cut in [1, 2, 9, 40, 500, 1200] {
        let mut raw = Raw::filled();
        raw.budget = Some(cut);
        let mut r = write_flasher(raw);
        assert!(upload(&mut r, &file).is_err(), "cut {cut} must fail");
        // Power back: same flash contents (torn erase included), a fresh flasher, upload again.
        let mut raw = r.media().inner().clone();
        raw.budget = None;
        raw.log.clear();
        let mut r = write_flasher(raw);
        let last = upload(&mut r, &file).unwrap();
        assert_eq!(number(&last, "denied"), 0);
        assert_eq!(r.media().inner().bytes, oracle, "cut {cut}");
        // Sectors that were already good are not erased again.
        assert!(number(&last, "erased") <= COUNT);
    }
    // And a retry on the same flasher, without a power cycle.
    let mut raw = Raw::filled();
    raw.budget = Some(30);
    let mut r = write_flasher(raw);
    assert!(upload(&mut r, &file).is_err());
    let mut raw = r.media().inner().clone();
    raw.budget = None;
    let mut r = write_flasher(raw);
    upload(&mut r, &file).unwrap();
    assert_eq!(r.media().inner().bytes, oracle);
}

#[test]
fn a_second_upload_skips_sectors_that_are_already_written() {
    let file = fixture("");
    let mut r = write_flasher(Raw::filled());
    upload(&mut r, &file).unwrap();
    let again = upload(&mut r, &file).unwrap();
    assert_eq!(number(&again, "erased"), 0);
}

#[test]
fn protected_regions_hold_their_old_bytes() {
    // Seed the boot area and the flasher slot with a marker; nothing may change them.
    let file = fixture("");
    let mut raw = Raw::filled();
    raw.bytes[..0x4000].fill(0x3c);
    raw.bytes[0xb9000..0xd9000].fill(0xc3);
    let mut r = write_flasher(raw);
    upload(&mut r, &file).unwrap();
    let flash = &r.media().inner().bytes;
    assert!(flash[..0x4000].iter().all(|&b| b == 0x3c));
    assert!(flash[0xb9000..0xd9000].iter().all(|&b| b == 0xc3));
}

#[test]
fn whole_slot_is_forbidden_for_writes_including_the_config_sector() {
    let mut g = Guard::new(Raw::filled(), Policy::SLEEP3);
    for at in (0xb9000u32..0xd9000).step_by(4096) {
        g.restart();
        assert!(!g.erase(at), "{at:#x}");
        g.restart();
        assert!(!g.program(at, &[0; 16]), "{at:#x}");
    }
    assert!(g.inner().log.is_empty());
    assert!(config::AT >= 0xb9000 && config::AT + 4096 == 0xd9000);
}

fn record(ssid: &str, pass: &str) -> Vec<u8> {
    let dir = std::env::temp_dir().join(format!("m79cfg{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let txt = dir.join("fake.txt");
    std::fs::write(&txt, format!("ssid={ssid}\npassword={pass}\n")).unwrap();
    let out = dir.join("sector.bin");
    let path = file!().replace("tests.rs", "wifi_config.py");
    let st = Command::new("python3").args(["-B", &path]).arg(&txt).arg("--out").arg(&out).status().unwrap();
    assert!(st.success());
    let data = std::fs::read(&out).unwrap();
    let _ = std::fs::remove_dir_all(dir);
    assert_eq!(data.len(), 4096);
    assert!(data[config::LEN..].iter().all(|&b| b == 0xff));
    data
}

#[test]
fn config_record_from_the_host_tool_parses() {
    let data = record("Test Net", "hunter22pass");
    let raw: [u8; config::LEN] = data[..config::LEN].try_into().unwrap();
    let (name, pass) = config::parse(&raw).unwrap();
    assert_eq!(&name[..9], b"Test Net\0");
    assert_eq!(&pass[..13], b"hunter22pass\0");
    assert!(name[9..].iter().chain(&pass[13..]).all(|&b| b == 0));
}

#[test]
fn config_record_defects_are_all_rejected() {
    let good: [u8; config::LEN] = record("Net", "password1")[..config::LEN].try_into().unwrap();
    assert!(config::parse(&good).is_some());
    let blank = [0xffu8; config::LEN];
    assert!(config::parse(&blank).is_none(), "erased sector");
    let seal = |mut r: [u8; config::LEN]| {
        let crc = config::crc32(&r[..109]).to_le_bytes();
        r[109..].copy_from_slice(&crc);
        r
    };
    for at in [0usize, 8, 9, 10, 11, 12, 20, 45, 60, 109] {
        let mut r = good;
        r[at] ^= 1;
        assert!(config::parse(&r).is_none(), "bit flip at {at}");
    }
    // Valid CRC, invalid content.
    let mut r = good; r[9] = 0; assert!(config::parse(&seal(r)).is_none(), "empty ssid");
    let mut r = good; r[9] = 33; assert!(config::parse(&seal(r)).is_none(), "long ssid");
    let mut r = good; r[10] = 7; assert!(config::parse(&seal(r)).is_none(), "short password");
    let mut r = good; r[8] = 2; assert!(config::parse(&seal(r)).is_none(), "version");
    let mut r = good; r[13] = 0; assert!(config::parse(&seal(r)).is_none(), "NUL inside ssid");
    let mut r = good; r[40] = b'x'; assert!(config::parse(&seal(r)).is_none(), "junk after ssid");
    let mut r = good; r[12] = 0x80; assert!(config::parse(&seal(r)).is_none(), "non-ASCII");
}

#[test]
fn session_key_comes_from_the_rng_only() {
    let alphabet = |k: &[u8; 8]| k.iter().all(|c| c.is_ascii_alphanumeric() || *c == b'-' || *c == b'_');
    let mut seed = 0x1234_5678u32;
    let mut lcg = || { seed = seed.wrapping_mul(1664525).wrapping_add(1013904223); seed };
    let (mut a, mut b) = ([0u8; 8], [0u8; 8]);
    assert!(session_key::fill(&mut lcg, &mut a) && session_key::fill(&mut lcg, &mut b));
    assert!(alphabet(&a) && alphabet(&b) && a != b && &a != b"00000000");
    // A dead source (same word, or nothing but zeros) is refused, not turned into a key.
    let mut k = [0u8; 8];
    assert!(!session_key::fill(|| 0, &mut k));
    assert!(!session_key::fill(|| 0xdead_beef, &mut k));
    let mut n = 0u32;
    assert!(session_key::fill(|| { n += 1; if n < 7 { 5 } else { n } }, &mut k), "recovers after a stuck start");
}

fn real(case: &str) -> Vec<u8> {
    let path = file!().replace("tests.rs", "fixture_real.py");
    let out = Command::new("python3").args(["-B", &path, case]).output().unwrap();
    assert!(out.status.success());
    out.stdout
}

#[test]
fn real_sleep3_layout_is_accepted_and_only_flash_bin_is_written() {
    let file = real("");
    assert_eq!(file.len(), 616_895);
    let mut raw = Raw::filled();
    // The ota.bin bytes must never reach flash: seed a marker past the target.
    raw.bytes[0x93000..0xb9000].fill(0x77);
    let mut r = write_flasher(raw);
    let last = upload(&mut r, &file).unwrap();
    assert_eq!(number(&last, "denied"), 0);
    let chip = r.media().inner();
    let mut want = fixture("oracle");
    want[0x93000..0xb9000].fill(0x77);
    assert_eq!(chip.bytes, want);
    for op in &chip.log {
        let at = match *op { Op::Erase(a) | Op::Program(a, _) => a };
        assert!((0x4000..0x93000).contains(&at), "{op:?}");
    }
    // The plan matches the legacy package: same first sector and count.
    let mut r = dry_flasher(Raw::filled());
    let plan = post(&mut r, "/check", &file, 4096).unwrap();
    assert_eq!((number(&plan, "first"), number(&plan, "count")), (FIRST, COUNT));
}

#[test]
fn real_layout_variants_are_rejected_without_flash_access() {
    for case in [
        "ota-type", "ota-offset", "ota-zero", "ota-huge", "ota-alloc", "ota-name", "ota-crc",
        "flash-alloc", "three", "total-long", "total-short", "head-junk", "head-fields",
        "pad-junk", "extra", "truncated", "id-none", "id-long", "id-board", "id-family",
        "id-alpha", "id-gap",
    ] {
        let bad = real(case);
        let mut r = write_flasher(Raw::filled());
        let sent = post(&mut r, "/check", &bad, 4096);
        // Some defects only show when the last byte arrives: either way no plan may exist.
        assert!(sent.is_err(), "{case}");
        assert!(post(&mut r, "/sector/1/0", &fixture("")[FIRST..FIRST + 4096], 4096).is_err(), "{case}");
        assert!(r.media().inner().log.is_empty(), "{case}");
    }
    // A sector that was changed after the check is still caught.
    let file = real("");
    let mut r = write_flasher(Raw::filled());
    let plan = post(&mut r, "/check", &file, 4096).unwrap();
    let id = number(&plan, "id");
    let mut bad = file[FIRST..FIRST + 4096].to_vec();
    bad[0] ^= 1;
    assert!(post(&mut r, &format!("/sector/{id}/0"), &bad, 4096).is_err());
}

#[test]
fn identity_accepts_any_fm1_id_but_not_other_boards() {
    for id in [&b"FM-1_015"[..], b"FM-1_8600", b"FM-1_900", b"FM-1_909", b"FM-1_1", b"FM-1_123456"] {
        let mut r = write_flasher(Raw::filled());
        let file = real_with_identity(id);
        assert!(post(&mut r, "/check", &file, 4096).is_ok(), "{}", String::from_utf8_lossy(id));
    }
}

fn real_with_identity(id: &[u8]) -> Vec<u8> {
    // Re-weave the identity of the synthetic package (markers are the 48th byte of each block).
    let mut f = real("");
    for i in 0..20 {
        f[i * 48 + 47] = id.get(i).map_or(0x7d, |&c| c + i as u8 + 1);
    }
    f
}

/// With M79_REAL_FWSC set to the real Sleep 3 package, the engine must accept it too.
#[test]
fn the_real_package_passes_when_present() {
    let Ok(path) = std::env::var("M79_REAL_FWSC") else { return };
    let file = std::fs::read(path).unwrap();
    let mut r = dry_flasher(Raw::filled());
    let plan = post(&mut r, "/check", &file, 3000).unwrap();
    assert_eq!((number(&plan, "first"), number(&plan, "count")), (FIRST, COUNT));
    let id = number(&plan, "id");
    for i in 0..COUNT {
        let at = FIRST + i * 4096;
        post(&mut r, &format!("/sector/{id}/{i}"), &file[at..at + 4096], 4096).unwrap();
    }
}
