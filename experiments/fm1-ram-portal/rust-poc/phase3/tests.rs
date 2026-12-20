// SPDX-License-Identifier: MIT
#[path = "core.rs"]
mod install;
mod sim;
use install::{Engine, Media};
use sim::Flash;
use std::process::Command;

fn fixture(case: &str) -> Vec<u8> {
    let out = Command::new("python3")
        .arg(file!().replace("tests.rs", "fixture.py"))
        .arg(case)
        .output()
        .unwrap();
    assert!(out.status.success());
    out.stdout
}
const FIRST: usize = 0x4414;
const N: u32 = 143;
fn sector(file: &[u8], i: u32) -> &[u8; 4096] {
    let start = FIRST + i as usize * 4096;
    file[start..start + 4096].try_into().unwrap()
}
fn check(e: &mut Engine, file: &[u8], step: usize) -> Result<(), &'static str> {
    e.begin(file.len() as u32, 0x856014, 1 << 20)?;
    for chunk in file.chunks(step) {
        e.feed(chunk)?;
    }
    let plan = e.finish()?;
    assert_eq!((plan.first, plan.count), (FIRST as u32, N));
    Ok(())
}
#[test]
fn invalid_preflight() {
    let file = fixture("");
    let mut flash = Flash::new();
    let old = flash.bytes.clone();
    let mut e = Engine::new();
    let mut reject = |bad: &[u8]| {
        assert!(check(&mut e, bad, 317).is_err());
        assert!(e.apply(0, sector(&file, 0), &mut flash).is_err());
        assert_eq!(flash.bytes, old);
    };
    for case in [
        "ota",
        "resource",
        "extra",
        "overflow",
        "overlap",
        "unaligned",
        "unknown",
        "short",
        "protected",
        "partial",
        "index",
        "address",
        "name",
        "length",
        "multi",
    ] {
        reject(&fixture(case));
    }
    for p in [0, 47, 70, 431, 959, 1007, 1044, file.len() - 1] {
        let mut bad = file.clone();
        bad[p] ^= if p == 1007 { 0x7d } else { 1 };
        reject(&bad);
    }
    reject(&file[..file.len() - 1]);
    let mut extra = file.clone();
    extra.push(0);
    reject(&extra);
    for (chip, cap) in [(0, 1 << 20), (0x856014, 1 << 21)] {
        check(&mut e, &file, 1).unwrap();
        assert!(e.begin(file.len() as u32, chip, cap).is_err());
        assert!(e.apply(0, sector(&file, 0), &mut flash).is_err());
    }
    for data in [&file[..file.len() - 1], &extra[..]] {
        e.begin(file.len() as u32, 0x856014, 1 << 20).unwrap();
        let _ = e.feed(data);
        assert!(e.finish().is_err());
    }
    assert_eq!(flash.bytes, old);
}
#[test]
fn order_and_nor() {
    let file = fixture("");
    let mut flash = Flash::new();
    let mut e = Engine::new();
    for i in [1, u32::MAX, 0] {
        check(&mut e, &file, 47).unwrap();
        assert!(e.apply(i, sector(&file, 1), &mut flash).is_err());
        assert!(e.apply(0, sector(&file, 0), &mut flash).is_err());
    }
    assert!(flash.bytes.iter().all(|&b| b == 0xa5));
    assert!(!flash.erase(0x3000));
    assert!(!flash.erase(0x93000));
    assert!(!flash.program(0x40ff, &[0; 2]));
    assert!(flash.program(0x4000, &[0]));
    assert!(!flash.program(0x4000, &[1]));
}

#[derive(Debug, Copy, Clone, PartialEq)]
enum Fault {
    Disconnect,
    Partial,
    Erase,
    Program,
    Mismatch,
    Read,
    Before,
    TornErase,
    After,
    MidPage,
    LostAck,
    PowerBeforeAck,
}
use Fault::*;

// The harness owns transport, power and instrumentation. Only Flash survives reload.
struct Rig {
    flash: Flash,
    target: u32,
    fault: Option<Fault>,
    stopped: bool,
    erases: Vec<u32>,
}
impl Rig {
    fn op(&self, at: u32, n: usize) {
        assert!(!self.stopped);
        assert!(at >= 0x4000 && at as usize + n <= 0x93000);
    }
    fn trip(&mut self, at: u32, f: Fault) -> bool {
        if at == self.target && self.fault == Some(f) {
            self.stopped = true;
            true
        } else {
            false
        }
    }
}
impl Media for Rig {
    fn erase(&mut self, at: u32) -> bool {
        self.op(at, 4096);
        if self.trip(at, Before) || self.trip(at, Erase) {
            return false;
        }
        if self.trip(at, TornErase) {
            self.flash.bytes[at as usize..at as usize + 2011].fill(255);
            return false;
        }
        self.erases.push(at);
        self.flash.erase(at) && !self.trip(at, After)
    }
    fn program(&mut self, at: u32, data: &[u8]) -> bool {
        self.op(at, data.len());
        assert_eq!(data.len(), 256);
        if self.trip(at - 512, Program) {
            return false;
        }
        if self.trip(at - 512, MidPage) {
            assert!(self.flash.program(at, &data[..71]));
            return false;
        }
        self.flash.program(at, data)
    }
    fn read(&mut self, at: u32, out: &mut [u8]) -> bool {
        self.op(at, out.len());
        assert!(self.flash.read(at, out));
        if self.trip(at, Read) {
            return false;
        }
        if self.trip(at - 3584, Mismatch) {
            out[511] ^= 1;
        }
        true
    }
}

fn usb_reload(flash: Flash, available: bool) -> Result<(Engine, Flash), Flash> {
    if available {
        Ok((Engine::new(), flash))
    } else {
        Err(flash)
    }
}

#[test]
fn recovery() {
    let file = fixture("");
    let oracle = fixture("oracle");
    for i in [0, N / 2, N - 1] {
        for fault in [
            Disconnect,
            Partial,
            Erase,
            Program,
            Mismatch,
            Read,
            Before,
            TornErase,
            After,
            MidPage,
            LostAck,
            PowerBeforeAck,
        ] {
            let at = 0x4000 + i * 4096;
            let mut rig = Rig {
                flash: Flash::new(),
                target: at,
                fault: Some(fault),
                stopped: false,
                erases: vec![],
            };
            let mut e = Engine::new();
            check(&mut e, &file, 509).unwrap();
            for j in 0..i {
                assert_eq!(e.apply(j, sector(&file, j), &mut rig), Ok(false));
            }
            let received = match fault {
                Disconnect => 0,
                Partial => 777,
                _ => 4096,
            };
            let body = &sector(&file, i)[..received];
            let ack = <&[u8; 4096]>::try_from(body).ok().and_then(|block| {
                let result = e.apply(i, block, &mut rig);
                if matches!(fault, LostAck | PowerBeforeAck) {
                    assert_eq!(result, Ok(i == N - 1));
                    return None;
                }
                assert!(rig.stopped);
                assert!(e.apply(i, block, &mut rig).is_err());
                result.ok()
            });
            assert_eq!(ack, None);
            let mut expected = vec![0xa5; 1 << 20];
            let a = at as usize;
            expected[0x4000..a].copy_from_slice(&oracle[0x4000..a]);
            let written = match fault {
                TornErase => {
                    expected[a..a + 2011].fill(255);
                    0
                }
                After | Program | MidPage => {
                    expected[a..a + 4096].fill(255);
                    match fault {
                        After => 0,
                        Program => 512,
                        _ => 583,
                    }
                }
                Mismatch | LostAck | PowerBeforeAck => 4096,
                _ => 0,
            };
            expected[a..a + written].copy_from_slice(&oracle[a..a + written]);
            assert!(rig.flash.bytes[..] == expected, "{i} {fault:?}");
            if matches!(fault, Before | TornErase | After | MidPage | PowerBeforeAck) {
                drop(e);
                let stranded = usb_reload(rig.flash, false).err().unwrap();
                assert!(stranded.bytes[..] == expected);
                (e, rig.flash) = usb_reload(stranded, true).ok().unwrap();
            }
            rig.fault = None;
            rig.stopped = false;
            rig.erases.clear();
            check(&mut e, &file, 4091).unwrap();
            for j in 0..N {
                assert_eq!(e.apply(j, sector(&file, j), &mut rig), Ok(j == N - 1));
            }
            let first_dirty = i + u32::from(written == 4096);
            assert_eq!(
                rig.erases,
                (first_dirty..N)
                    .map(|j| 0x4000 + j * 4096)
                    .collect::<Vec<_>>()
            );
            assert!(rig.flash.bytes[..] == oracle);
        }
    }
}

#[test]
fn interrupted_check_cannot_reuse_plan() {
    let file = fixture("");
    let oracle = fixture("oracle");
    for cut in [0, FIRST, file.len() / 2, file.len() - 1] {
        let mut e = Engine::new();
        let mut flash = Flash::new();
        check(&mut e, &file, 4096).unwrap();
        e.begin(file.len() as u32, 0x856014, 1 << 20).unwrap();
        e.feed(&file[..cut]).unwrap();
        assert!(e.apply(0, sector(&file, 0), &mut flash).is_err());
        assert!(flash.bytes.iter().all(|&b| b == 0xa5));
        check(&mut e, &file, 48).unwrap();
        for j in 0..N {
            assert_eq!(e.apply(j, sector(&file, j), &mut flash), Ok(j == N - 1));
        }
        assert!(flash.bytes[..] == oracle);
    }
}
