// SPDX-License-Identifier: MIT
//! The WIFI item's loader (rust/src/wifi.rs) on a flash of memory: SHA-256 against known digests, and `load`'s every
//! refusal. The menu's use of it is in boot.rs's scenarios (`t_wifi_menu`).
use crate::formats::{Flash, crc16};
use crate::wifi::{PIN, Pin, Refusal, load, sha256};
use crate::wifi_slot::{SLOT, SLOT_SIZE, SLOTS};
use std::cell::Cell;

fn hex(d: [u8; 32]) -> String {
    d.iter().map(|b| format!("{b:02x}")).collect()
}

fn pattern(n: usize) -> Vec<u8> {
    (0..n).map(|i| (i * 7 + n) as u8).collect()
}

#[test]
fn sha256_known_digests() {
    assert_eq!(
        hex(sha256(b"abc")),
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
    assert_eq!(
        hex(sha256(
            b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"
        )),
        "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"
    );
    // The padding at its edges: 55 bytes fill a block with the length, 56 push it into a second.
    for (n, digest) in [
        (
            0,
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        ),
        (
            55,
            "81afe5b788dc2ce138ff83d9b20164db75a94d75d2b2432eea4a0ef605088c72",
        ),
        (
            56,
            "2aba54f0ac632420a2b502431408866e40e1d5e430df4cd822642c78ab2eb9c1",
        ),
        (
            63,
            "733d3d4ee79ee67145bf73da13588f6f235d37414fc64b14a2f00f1762792f5e",
        ),
        (
            64,
            "79322907b3e9d013d7dc2c2f256674dbf733045cde01df3539271c6f5605feb8",
        ),
        (
            65,
            "d85c007c6eb440f085afa2b84f6f2bce4658b240e9f62cb1364bf0485a57e720",
        ),
        (
            119,
            "6c87eedf096b345de205b702e5223b73b447a3207791ded3ea007ba15ed6736e",
        ),
        (
            120,
            "42500cf6a1e3936d6b9e0bcfe296d654b63255e525487d3634d0b15fde591c4d",
        ),
        (
            128,
            "489d55fea9a73af36b6dd0be7b4117d8e5683386d39544e8a44c99a87f368707",
        ),
        (
            1000,
            "6b0df76627243d095b0c4400cb658b7e804dd03461cc03aee8fc8fe0bcada168",
        ),
    ] {
        assert_eq!(hex(sha256(&pattern(n))), digest, "{n} bytes");
    }
    assert_eq!(
        hex(sha256(&vec![b'a'; 1_000_000])),
        "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"
    );
}

/// A flash of memory. `fail_read` makes the nth read fail (1 is the first); `swap_trailer` changes the file's last
/// byte after the first read, as a torn write could.
struct Mem {
    data: Vec<u8>,
    reads: Cell<u32>,
    fail_read: u32,
    swap_trailer: bool,
}

impl Flash for Mem {
    fn capacity(&self) -> u32 {
        self.data.len() as u32
    }

    fn read_inside(&self, address: u32, dst: &mut [u8]) -> bool {
        self.reads.set(self.reads.get() + 1);
        if self.reads.get() == self.fail_read {
            return false;
        }
        dst.copy_from_slice(&self.data[address as usize..][..dst.len()]);
        if self.swap_trailer && self.reads.get() == 2 {
            *dst.last_mut().unwrap() ^= 1;
        }
        true
    }
}

/// An APP1 file of `n` bytes, and a flash with it in the slot.
fn app(n: usize) -> Vec<u8> {
    let mut file = pattern(n);
    file[n - 8..n - 4].copy_from_slice(b"APP1");
    let crc = crc16(0, &file[..n - 8]);
    file[n - 4..n - 2].copy_from_slice(&crc.to_le_bytes());
    file[n - 2] = 1;
    file[n - 1] = 1;
    file
}

fn flash(file: &[u8], capacity: usize) -> Mem {
    let mut data = vec![0xff; capacity];
    data[SLOT as usize..][..file.len()].copy_from_slice(file);
    Mem {
        data,
        reads: Cell::new(0),
        fail_read: 0,
        swap_trailer: false,
    }
}

fn pin(file: &[u8]) -> Pin {
    Pin {
        len: file.len() as u32,
        sha256: sha256(file),
    }
}

const CAPACITY: usize = 0x10_0000;

#[test]
fn good_file_loads_identically() {
    for n in [16, 17, 4099, SLOT_SIZE as usize] {
        let file = app(n);
        let mut ram = vec![0u8; SLOT_SIZE as usize];
        assert_eq!(
            load(&flash(&file, CAPACITY), &pin(&file), &mut ram),
            Ok(()),
            "{n}"
        );
        assert_eq!(ram[..n], file[..]);
    }
}

#[test]
fn the_build_without_a_pin_refuses() {
    let file = app(4099);
    let mut ram = vec![0u8; SLOT_SIZE as usize];
    assert_eq!(
        load(&flash(&file, CAPACITY), &PIN, &mut ram),
        Err(Refusal::NotPinned)
    );
    let mut p = pin(&file);
    p.sha256 = [0; 32];
    assert_eq!(
        load(&flash(&file, CAPACITY), &p, &mut ram),
        Err(Refusal::NotPinned)
    );
}

#[test]
fn bounds_come_before_any_read() {
    let file = app(4099);
    let mut ram = vec![0u8; SLOT_SIZE as usize];
    for len in [1, 15, SLOT_SIZE + 1, u32::MAX] {
        let mut p = pin(&file);
        p.len = len;
        let f = flash(&file, CAPACITY);
        assert_eq!(load(&f, &p, &mut ram), Err(Refusal::Bounds), "{len}");
        assert_eq!(f.reads.get(), 0, "{len}");
    }
    // The flash ends inside the file, or before the slot.
    for capacity in [SLOT as usize + 4098, SLOT as usize, 0x1000] {
        let f = Mem {
            data: vec![0xff; capacity],
            reads: Cell::new(0),
            fail_read: 0,
            swap_trailer: false,
        };
        assert_eq!(
            load(&f, &pin(&file), &mut ram),
            Err(Refusal::Bounds),
            "{capacity}"
        );
        assert_eq!(f.reads.get(), 0);
    }
    // RAM too small.
    assert_eq!(
        load(&flash(&file, CAPACITY), &pin(&file), &mut ram[..4098]),
        Err(Refusal::Bounds)
    );
}

#[test]
fn a_file_that_is_not_the_app_is_refused() {
    let mut ram = vec![0u8; SLOT_SIZE as usize];
    let base = app(4099);
    // Erased slot; wrong magic, board and format (each with its CRC and digest right).
    let blank = vec![0xff; 4099];
    assert_eq!(
        load(&flash(&blank, CAPACITY), &pin(&base), &mut ram),
        Err(Refusal::Trailer)
    );
    for (at, value) in [
        (4099 - 8, b'X'),
        (4099 - 2, 2),
        (4099 - 2, 0),
        (4099 - 1, 2),
        (4099 - 1, 0),
    ] {
        let mut file = base.clone();
        file[at] = value;
        assert_eq!(
            load(&flash(&file, CAPACITY), &pin(&file), &mut ram),
            Err(Refusal::Trailer),
            "{at}"
        );
    }
    // A trailer that changes between its read and the file's.
    let mut f = flash(&base, CAPACITY);
    f.swap_trailer = true;
    assert_eq!(load(&f, &pin(&base), &mut ram), Err(Refusal::Trailer));
}

#[test]
fn crc_and_digest_are_both_needed() {
    let mut ram = vec![0u8; SLOT_SIZE as usize];
    let base = app(4099);
    // A body bit flipped, the pin following it: the CRC refuses.
    let mut bad = base.clone();
    bad[100] ^= 0x10;
    assert_eq!(
        load(&flash(&bad, CAPACITY), &pin(&bad), &mut ram),
        Err(Refusal::Crc)
    );
    // Another file whose CRC is right: not the pinned one.
    let mut other = base.clone();
    other[100] ^= 0x10;
    let crc = crc16(0, &other[..4099 - 8]);
    other[4099 - 4..4099 - 2].copy_from_slice(&crc.to_le_bytes());
    assert_eq!(
        load(&flash(&other, CAPACITY), &pin(&base), &mut ram),
        Err(Refusal::Digest)
    );
    // One bit of the pin.
    let mut p = pin(&base);
    p.sha256[31] ^= 1;
    assert_eq!(
        load(&flash(&base, CAPACITY), &p, &mut ram),
        Err(Refusal::Digest)
    );
    // The pin's length one short of the file in the slot: the trailer is then not the file's.
    let mut p = pin(&base);
    p.len -= 1;
    assert_ne!(load(&flash(&base, CAPACITY), &p, &mut ram), Ok(()));
}

#[test]
fn a_read_fault_is_a_refusal() {
    let mut ram = vec![0u8; SLOT_SIZE as usize];
    let file = app(4099);
    for nth in [1, 2] {
        let mut f = flash(&file, CAPACITY);
        f.fail_read = nth;
        assert_eq!(load(&f, &pin(&file), &mut ram), Err(Refusal::Read), "{nth}");
    }
}

/// M81: the flasher may sit at any candidate slot; the pin decides which copy runs.
#[test]
fn the_pinned_file_is_found_at_any_candidate_slot() {
    let file = app(4099);
    let stale = app(4101);
    let mut ram = vec![0u8; SLOT_SIZE as usize];
    assert_eq!(SLOTS[0] as u32 * 4096, SLOT, "the first candidate is the fixed slot");
    for &sector in SLOTS.iter() {
        let at = sector as usize * 4096;
        // Alone at the candidate.
        let mut f = flash(&[], CAPACITY);
        f.data[at..][..file.len()].copy_from_slice(&file);
        assert_eq!(load(&f, &pin(&file), &mut ram), Ok(()), "{sector:#x}");
        assert_eq!(&ram[..file.len()], &file[..]);
        // With a stale (valid APP1, not the pinned one) copy at every other candidate, and on the fixed slot.
        for &other in SLOTS.iter().filter(|&&o| o != sector) {
            f.data[other as usize * 4096..][..stale.len()].copy_from_slice(&stale);
        }
        let mut ram = vec![0u8; SLOT_SIZE as usize];
        assert_eq!(load(&f, &pin(&file), &mut ram), Ok(()), "{sector:#x} with stale copies");
        assert_eq!(&ram[..file.len()], &file[..]);
    }
    // At a sector that is not a candidate: refused, as the first candidate's refusal.
    let mut f = flash(&[], CAPACITY);
    f.data[0xc0000..][..file.len()].copy_from_slice(&file);
    assert_eq!(load(&f, &pin(&file), &mut ram), Err(Refusal::Trailer));
    // Only stale copies (the pinned length ends inside them, not at a trailer): the first candidate's refusal.
    let mut f = flash(&stale, CAPACITY);
    f.data[0xce000..][..stale.len()].copy_from_slice(&stale);
    assert_eq!(load(&f, &pin(&file), &mut ram), Err(Refusal::Trailer));
    // A same-length stale copy with a good trailer and CRC: the digest refuses.
    let other = app(4099).iter().enumerate().map(|(i, &b)| if i == 5 { b ^ 1 } else { b }).collect::<Vec<u8>>();
    let mut other = other;
    let crc = crc16(0, &other[..4091]);
    other[4095..4097].copy_from_slice(&crc.to_le_bytes());
    let f = flash(&other, CAPACITY);
    assert_eq!(load(&f, &pin(&file), &mut ram), Err(Refusal::Digest));
}
