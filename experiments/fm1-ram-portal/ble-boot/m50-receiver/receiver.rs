#![no_std]
// One volatile session per boot. ATT Write Request -> success or application error.
#[derive(Clone)]
struct Receiver {
    data: [u8; 256],
    total: u16,
    next: u16,
    last: u16,
}

fn crc(bytes: &[u8]) -> u16 {
    let mut c = 0xffffu16;
    for &b in bytes {
        c ^= (b as u16) << 8;
        for _ in 0..8 {
            c = if c & 0x8000 == 0 {
                c << 1
            } else {
                (c << 1) ^ 0x1021
            };
        }
    }
    c
}

impl Receiver {
    const EMPTY: Self = Self {
        data: [0; 256],
        total: 0,
        next: 0,
        last: 0,
    };

    fn accept(&mut self, packet: &[u8]) -> bool {
        if !(7..=20).contains(&packet.len()) || crc(packet) != 0 {
            return false;
        }
        let total = u16::from_le_bytes([packet[0], packet[1]]);
        let offset = u16::from_le_bytes([packet[2], packet[3]]);
        let bytes = &packet[4..packet.len() - 2];
        let end = offset as usize + bytes.len();
        if total as usize > self.data.len()
            || end > total as usize
            || (self.next != 0 && self.total != total)
        {
            return false;
        }
        let dest = &mut self.data[offset as usize..end];
        if offset != self.next {
            return offset == self.last && end == self.next as usize && dest == bytes;
        }
        dest.copy_from_slice(bytes);
        self.total = total;
        self.last = offset;
        self.next = end as u16;
        true
    }
}

/// # Safety
/// Caller serializes all writes and provides n readable bytes for this call.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn receive(p: *const u8, n: u16) -> u8 {
    static mut STATE: Receiver = Receiver::EMPTY;
    let state = unsafe { &mut *(&raw mut STATE) };
    if state.accept(unsafe { core::slice::from_raw_parts(p, n as usize) }) {
        0
    } else {
        0x80
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    extern crate std;
    use std::vec::Vec;
    pub(super) fn frame(total: u16, offset: u16, bytes: &[u8]) -> Vec<u8> {
        let mut v = total.to_le_bytes().to_vec();
        v.extend(offset.to_le_bytes());
        v.extend(bytes);
        v.extend(crc(&v).to_be_bytes());
        v
    }
    #[test]
    fn corrupt() {
        assert_eq!(crc(b"123456789"), 0x29b1);
        let mut r = Receiver::EMPTY;
        let good = frame(14, 0, &[42; 14]);
        for bit in 0..160 {
            let mut bad = good.clone();
            bad[bit / 8] ^= 1 << (bit % 8);
            assert!(!r.accept(&bad));
        }
        assert_eq!(r.next, 0);
        assert!(r.accept(&good));
    }
    #[test]
    fn bounds() {
        let mut r = Receiver::EMPTY;
        for bad in [
            Vec::new(),
            frame(1, 0, &[]),
            frame(0, 0, &[1]),
            frame(257, 0, &[1]),
            frame(256, 65535, &[1]),
            frame(256, 0, &[1; 15]),
            frame(1, 0, &[1, 2]),
        ] {
            assert!(!r.accept(&bad));
        }
        for i in (0..256).step_by(14) {
            let p = frame(256, i, &[7; 14][..14.min(256 - i as usize)]);
            assert!(r.accept(&p));
            assert!(r.accept(&p));
        }
        assert_eq!(r.data, [7; 256]);
        assert!(!r.accept(&frame(256, 256, &[7])));
    }
    #[test]
    fn stop_and_wait() {
        let mut r = Receiver::EMPTY;
        let first = frame(3, 0, &[2, 3]);
        let last = frame(3, 2, &[4]);
        assert!(!r.accept(&last));
        assert!(r.accept(&first));
        assert!(!r.accept(&frame(3, 0, &[2, 4])));
        assert!(!r.accept(&frame(3, 1, &[3])));
        assert!(!r.accept(&frame(4, 2, &[4])));
        assert!(r.accept(&first));
        assert!(r.accept(&last));
        assert!(!r.accept(&first));
        assert!(r.accept(&last));
        assert_eq!(&r.data[..3], &[2, 3, 4]);
    }
}

#[cfg(all(test, compare_c))]
#[test]
fn shared_vectors() {
    unsafe extern "C" {
        fn c_receive(p: *const u8, n: u16) -> u8;
    }
    fn check(p: &[u8], expected: u8) {
        let n = p.len() as u16;
        // Only this test touches either global session.
        unsafe {
            assert_eq!(receive(p.as_ptr(), n), expected);
            assert_eq!(c_receive(p.as_ptr(), n), expected);
        }
    }
    use tests::frame;
    for p in [
        frame(257, 0, &[1]),
        frame(0, 0, &[]),
        frame(1, 65535, &[1]),
        frame(256, 0, &[1; 15]),
        frame(256, 1, &[1]),
    ] {
        check(&p, 0x80);
    }
    for off in (0..256).step_by(14) {
        let len = 14.min(256 - off as usize);
        let packet = frame(256, off, &[off as u8; 14][..len]);
        for bit in 0..packet.len() * 8 {
            let mut bad = packet.clone();
            bad[bit / 8] ^= 1 << (bit % 8);
            check(&bad, 0x80);
        }
        check(&packet, 0);
        check(&frame(256, off, &[1; 14][..len]), 0x80);
        check(&frame(255, off, &[off as u8; 14][..len]), 0x80);
        check(&packet, 0);
    }
    check(&frame(256, 0, &[0; 14]), 0x80);
    check(&frame(256, 256, &[1]), 0x80);
}
