// SPDX-License-Identifier: MIT
mod http;
#[cfg(test)]
#[path = "../backup/apps/wifi/http.rs"]
mod legacy;
mod receiver;
#[allow(dead_code)]
#[path = "../backup/apps/wifi/wire.rs"]
mod wire;
#[cfg(test)]
mod raw {
    pub fn read(_: u32, _: &mut [u8]) -> bool {
        panic!("unexpected read")
    }
    pub fn chip() -> u32 {
        panic!("unexpected chip query")
    }
}
const KEY: &[u8; 8] = b"TEST_123";

// Phase 02 host adapter with independently replaceable slots and bounded writes.
mod tcp {
    pub const CONNS: usize = 2;
    pub trait Wire {}
    impl Wire for () {}
    #[derive(Default)]
    pub struct Slot {
        pub id: u32,
        pub rx: std::collections::VecDeque<u8>,
        pub tx: Vec<u8>,
        pub fin: bool,
        pub closed: bool,
    }
    #[derive(Default)]
    pub struct Tcp(pub [Slot; CONNS], pub usize);
    impl Tcp {
        pub fn conn(&self, i: usize) -> u32 {
            self.0[i].id
        }
        pub fn peek(&self, i: usize, off: usize, b: &mut [u8]) -> usize {
            let src = &self.0[i].rx;
            let n = b.len().min(src.len() - off);
            for (dst, byte) in b.iter_mut().zip(src.range(off..off + n)) {
                *dst = *byte;
            }
            n
        }
        pub fn take(&mut self, i: usize, n: usize) {
            self.0[i].rx.drain(..n);
        }
        pub fn avail(&self, i: usize) -> usize {
            self.0[i].rx.len()
        }
        pub fn eof(&self, i: usize) -> bool {
            self.peer_fin(i) && self.avail(i) == 0
        }
        pub fn peer_fin(&self, i: usize) -> bool {
            self.0[i].fin
        }
        #[cfg(test)]
        pub fn space(&self, _: usize) -> usize {
            self.1
        }
        pub fn write(&mut self, i: usize, d: &[u8]) -> usize {
            let n = d.len().min(self.1);
            self.0[i].tx.extend_from_slice(&d[..n]);
            n
        }
        pub fn close(&mut self, _: &mut dyn Wire, i: usize) {
            self.0[i].closed = true
        }
        pub fn abort(&mut self, _: &mut dyn Wire, i: usize) {
            self.0[i] = Slot::default()
        }
    }
}

fn main() -> std::io::Result<()> {
    use std::io::{ErrorKind, Read, Write};
    use std::net::{TcpListener, TcpStream};
    let listener = TcpListener::bind("127.0.0.1:0")?;
    listener.set_nonblocking(true)?;
    println!("http://{}/#TEST_123", listener.local_addr()?);
    let mut sockets: [Option<TcpStream>; 2] = [None, None];
    let mut draining = [None; 2];
    let mut t = tcp::Tcp(Default::default(), 113);
    let mut server = http::Server::new();
    let start = std::time::Instant::now();
    let mut id = 0u32;
    let mut buf = [0; 3072];
    loop {
        for ((sock, slot), drain) in sockets.iter_mut().zip(&mut t.0).zip(&mut draining) {
            if sock.is_none() {
                if let Ok((stream, _)) = listener.accept() {
                    stream.set_nonblocking(true)?;
                    *sock = Some(stream);
                    id = id.wrapping_add(1).max(1);
                    *slot = tcp::Slot {
                        id,
                        ..Default::default()
                    };
                }
            }
            let Some(stream) = sock else { continue };
            if !slot.closed && !slot.fin && slot.rx.len() < 8192 {
                let cap = buf.len().min(8192 - slot.rx.len());
                match stream.read(&mut buf[..cap]) {
                    Ok(0) => slot.fin = true,
                    Ok(n) => slot.rx.extend(&buf[..n]),
                    Err(e) if e.kind() == ErrorKind::WouldBlock => (),
                    Err(_) => slot.id = 0,
                }
            }
            if !slot.tx.is_empty() {
                match stream.write(&slot.tx) {
                    Ok(n) => {
                        slot.tx.drain(..n);
                    }
                    Err(e) if e.kind() == ErrorKind::WouldBlock => (),
                    Err(_) => slot.id = 0,
                }
            }
            // Early rejections may race bytes already in flight. Send FIN first,
            // then discard unread data so closing the socket does not reset the reply.
            if slot.closed && slot.tx.is_empty() && !slot.fin {
                let since = drain.get_or_insert_with(|| {
                    let _ = stream.shutdown(std::net::Shutdown::Write);
                    std::time::Instant::now()
                });
                match stream.read(&mut buf) {
                    Ok(0) => slot.fin = true,
                    Ok(_) => (),
                    Err(e) if e.kind() == ErrorKind::WouldBlock => (),
                    Err(_) => slot.id = 0,
                }
                if since.elapsed().as_secs() >= 2 {
                    slot.id = 0;
                }
            }
            if slot.id == 0 || (slot.closed && slot.tx.is_empty() && slot.fin) {
                *drain = None;
                *sock = None;
                slot.id = 0;
            }
        }
        http::poll(
            &mut t,
            &mut (),
            &mut server,
            &mut buf,
            KEY,
            start.elapsed().as_millis() as u32,
        );
        std::thread::park_timeout(std::time::Duration::from_millis(1));
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    const HEAD: &[u8] = b"POST /probe HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: 4096\r\n\r\n";
    const GET: &[u8] = b"GET / HTTP/1.1\r\n\r\n";
    const RECEIPT: &str = r#"{"bytes":4096,"crc32":"a2912082"}"#;
    fn request() -> Vec<u8> {
        HEAD.iter()
            .copied()
            .chain((0..=255).cycle().take(4096))
            .collect()
    }
    fn slot(id: u32, data: &[u8]) -> tcp::Slot {
        tcp::Slot {
            id,
            rx: data.iter().copied().collect(),
            ..Default::default()
        }
    }
    fn poll(t: &mut tcp::Tcp, s: &mut http::Server, ms: u32) {
        http::poll(t, &mut (), s, &mut [0; 3072], KEY, ms)
    }
    fn reply(t: &mut tcp::Tcp, s: &mut http::Server, i: usize, ms: u32) -> String {
        for _ in 0..5000 {
            poll(t, s, ms);
            if t.0[i].closed {
                let msg = String::from_utf8(t.0[i].tx.clone()).unwrap();
                assert!(msg.contains("Connection: close\r\nCache-Control: no-store"));
                return msg;
            }
        }
        panic!("no reply")
    }
    #[test]
    fn legacy_probe() {
        let mut t = tcp::Tcp([slot(1, &request()), Default::default()], 4096);
        let mut r = [legacy::EMPTY; 2];
        for _ in 0..3 {
            legacy::poll(&mut t, &mut (), &mut r, &mut [0; 3072], KEY)
        }
        assert!(t.0[0].closed && t.0[0].tx.ends_with(b"\r\n\r\na2912082"));
    }
    #[test]
    fn split_and_short_writes() {
        let data = request();
        for split in (0..=HEAD.len()).chain([HEAD.len() + 1, 3072, data.len() - 1, data.len()]) {
            let mut s = http::Server::new();
            let mut t = tcp::Tcp([slot(1, &data[..split]), slot(2, GET)], 0);
            poll(&mut t, &mut s, 0);
            assert!(t.0[0].rx.len() <= HEAD.len() || t.0[0].rx.len() == split - 3072);
            t.0[0].rx.extend(&data[split..]);
            poll(&mut t, &mut s, 1);
            assert!(!t.0[1].closed);
            t.1 = 3;
            let msg = reply(&mut t, &mut s, 0, 2);
            assert!(msg.starts_with("HTTP/1.1 200 "));
            assert_eq!(msg.split_once("\r\n\r\n").unwrap().1, RECEIPT);
            assert_eq!(
                reply(&mut t, &mut s, 1, 2)
                    .split_once("\r\n\r\n")
                    .unwrap()
                    .1,
                include_str!("index.html")
            );
        }
    }
    #[test]
    fn timeout_survives_unrelated_requests() {
        let mut s = http::Server::new();
        let mut t = tcp::Tcp([slot(1, HEAD), Default::default()], 512);
        poll(&mut t, &mut s, 0);
        poll(&mut t, &mut s, 10000);
        let p = s.progress.unwrap();
        assert_eq!(p.state, http::State::Timeout);
        for data in [
            b"GET / HTTP/1.1\r\n\r\n".as_slice(),
            b"POST /probe HTTP/1.1\r\n\r\n",
        ] {
            t.0[0] = slot(2, data);
            poll(&mut t, &mut s, 10001);
            assert_eq!(s.progress, Some(p));
            t.0[0] = Default::default();
            poll(&mut t, &mut s, 10002);
        }
    }
    #[test]
    fn busy_and_expiry() {
        let mut s = http::Server::new();
        let mut t = tcp::Tcp([slot(1, HEAD), slot(2, &request())], 17);
        let now = u32::MAX - 100;
        assert!(reply(&mut t, &mut s, 1, now).starts_with("HTTP/1.1 409 "));
        poll(&mut t, &mut s, 9898);
        assert_eq!(t.conn(0), 1);
        t.0[1] = slot(3, &request());
        assert!(reply(&mut t, &mut s, 1, 9899).ends_with(RECEIPT));
        assert_eq!(t.conn(0), 0);
    }
    #[test]
    fn release_replaced_owner_before_polling_other_slot() {
        for id in [0, 7] {
            let mut s = http::Server::new();
            let mut t = tcp::Tcp([Default::default(), slot(2, &request()[..300])], 8);
            poll(&mut t, &mut s, 0);
            t.0 = [slot(3, &request()), slot(id, &[])];
            assert!(reply(&mut t, &mut s, 0, 1).ends_with(RECEIPT));
        }
    }
    #[test]
    fn eof_and_excess() {
        for n in [
            10,
            HEAD.len(),
            HEAD.len() + 1,
            HEAD.len() + 2048,
            HEAD.len() + 4095,
            HEAD.len() + 4097,
        ] {
            let mut data = request();
            data.resize(n, 0);
            let mut t = tcp::Tcp([slot(1, &data), Default::default()], 31);
            t.0[0].fin = true;
            let mut s = http::Server::new();
            assert!(reply(&mut t, &mut s, 0, 0).starts_with("HTTP/1.1 400 "));
            t.0[0] = slot(2, &request());
            assert!(reply(&mut t, &mut s, 0, 1).ends_with(RECEIPT));
        }
    }
    fn stream(t: &mut tcp::Tcp, s: &mut http::Server, id: u32, length: usize, consumed: usize) {
        let head =
            format!("POST /probe HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: {length}\r\n\r\n");
        t.0[0] = slot(id, &[]);
        let rx = &mut t.0[0].rx;
        rx.reserve_exact(8192);
        rx.extend(head.bytes());
        let mut sent = 0;
        let mut wrapped = false;
        while sent < consumed || t.avail(0) > 0 {
            let rx = &mut t.0[0].rx;
            let end = consumed.min(sent + 8192 - rx.len());
            rx.extend((sent..end).map(|i| i as u8));
            wrapped |= !rx.as_slices().1.is_empty();
            sent = end;
            let before = t.avail(0);
            poll(t, s, 1);
            assert!((1..=3072).contains(&(before - t.avail(0))));
        }
        if consumed > 16384 {
            assert!(wrapped);
        }
    }

    #[test]
    fn ring_wrap_and_lengths() {
        for (n, crc) in [
            (1, "d202ef8d"),
            (204800, "fa8191cc"),
            (1048575, "04a8505f"),
            (1048576, "04d0e435"),
        ] {
            let mut s = http::Server::new();
            let mut t = tcp::Tcp(Default::default(), 1);
            stream(&mut t, &mut s, 1, n, n);
            let msg = reply(&mut t, &mut s, 0, 2);
            assert_eq!(
                msg.split_once("\r\n\r\n").unwrap().1,
                format!(r#"{{"bytes":{n},"crc32":"{crc}"}}"#)
            );
        }
    }

    #[test]
    fn disconnect_and_lost_reply_restart_at_zero() {
        let n = receiver::MAX_SIZE;
        for consumed in [1, n / 2, n - 1, n] {
            let mut s = http::Server::new();
            let mut t = tcp::Tcp(Default::default(), 1);
            stream(&mut t, &mut s, 1, n, consumed);
            assert_eq!(t.0[0].tx.len(), usize::from(consumed == n));
            assert_eq!(
                s.progress.unwrap().state,
                if consumed == n {
                    http::State::Reply
                } else {
                    http::State::Receiving
                }
            );
            t.0[0] = Default::default();
            poll(&mut t, &mut s, 1);
            assert_eq!(
                s.progress.unwrap().state,
                if consumed == n {
                    http::State::ReplyLost
                } else {
                    http::State::Disconnected
                }
            );
            stream(&mut t, &mut s, 2, n, n);
            assert!(
                reply(&mut t, &mut s, 0, 3).ends_with(r#"{"bytes":1048576,"crc32":"04d0e435"}"#)
            );
        }
    }
}

// Drive the unmodified device TCP rings in memory, including its actual FIN state.
#[cfg(all(test, device_tcp))]
extern crate self as kit;
#[cfg(all(test, device_tcp))]
pub mod mem {
    pub fn copy(dst: &mut [u8], src: &[u8]) {
        dst.copy_from_slice(src)
    }
}
#[cfg(all(test, device_tcp))]
#[allow(dead_code)]
#[path = "../backup/apps/wifi/tcp.rs"]
mod device_tcp;
#[cfg(all(test, device_tcp))]
mod device {
    use super::{device_tcp as tcp, receiver, KEY};
    use tcp::{State, Tcp};
    include!("peer_fin.rs");
    mod http {
        include!("http.rs");
    }

    mod receipt {
        include!("receipt.rs");
    }
    struct Wire {
        fins: Vec<u32>,
        sequences: Vec<u32>,
        buf: [u8; 1600],
        ack: u32,
        body: Vec<u8>,
    }
    impl tcp::Wire for Wire {
        fn segment(&mut self, _: u32) -> Option<&mut [u8]> {
            Some(&mut self.buf)
        }
        fn send(&mut self, _: u32, n: usize) {
            assert_eq!(self.buf[13] & 4, 0, "unexpected reset");
            if self.buf[13] & 2 != 0 {
                self.ack = u32::from_be_bytes(self.buf[4..8].try_into().unwrap()).wrapping_add(1);
            }
            let seq = u32::from_be_bytes(self.buf[4..8].try_into().unwrap());
            if self.buf[13] & 1 != 0 {
                self.fins.push(seq);
            }
            if n > (self.buf[12] >> 4) as usize * 4 {
                self.sequences.push(seq);
            }
            self.body
                .extend_from_slice(&self.buf[(self.buf[12] >> 4) as usize * 4..n]);
        }
    }
    impl Wire {
        fn new() -> Self {
            Self {
                buf: [0; 1600],
                ack: 0,
                body: vec![],
                fins: vec![],
                sequences: vec![],
            }
        }
        fn input(&mut self, t: &mut Tcp, seq: u32, flags: u8, data: &[u8]) {
            let mut seg = vec![0; 20];
            seg[..4].copy_from_slice(&[1, 0, 0, 80]);
            seg[4..8].copy_from_slice(&seq.to_be_bytes());
            seg[8..12].copy_from_slice(&self.ack.to_be_bytes());
            seg[12..16].copy_from_slice(&[0x50, flags, 0x20, 0]);
            seg.extend_from_slice(data);
            let mut sum = 1 + 2 + 6 + seg.len() as u32;
            for pair in seg.chunks(2) {
                sum += u16::from_be_bytes([pair[0], *pair.get(1).unwrap_or(&0)]) as u32;
            }
            while sum > 65535 {
                sum = (sum & 65535) + (sum >> 16);
            }
            seg[16..18].copy_from_slice(&(!(sum as u16)).to_be_bytes());
            t.rx(self, 0, 1, 2, &seg);
        }
    }
    #[test]
    fn fin_with_unread_ring() {
        for size in [None, Some(4095), Some(4096), Some(4097)] {
            let mut t = Tcp::new();
            t.ip = 2;
            t.listen(80, 1460, 1460);
            let mut w = Wire::new();
            let mut server = http::Server::new();
            let mut scratch = [0; 3072];
            w.input(&mut t, 0, 2, &[]);
            let mut data = b"POST /prob".to_vec();
            if let Some(n) = size {
                data.extend_from_slice(
                    b"e HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: 4096\r\n\r\n",
                );
                data.extend((0..n).map(|i| i as u8));
            }
            let mut seq = 1;
            for chunk in data.chunks(1400) {
                w.input(&mut t, seq, 0x10, chunk);
                seq += chunk.len() as u32;
            }
            if size.is_none() {
                http::poll(&mut t, &mut w, &mut server, &mut scratch, KEY, 0);
                assert_eq!(t.avail(0), 10);
            }
            w.input(&mut t, seq, 0x11, &[]);
            assert!(t.peer_fin(0) && !t.eof(0));
            for ms in 1..=data.len().div_ceil(3072) as u32 {
                http::poll(&mut t, &mut w, &mut server, &mut scratch, KEY, ms);
                t.poll(&mut w, ms);
            }
            assert_eq!(
                server.progress.map(|p| p.state),
                size.map(|n| match n {
                    4095 => http::State::Short,
                    4096 => http::State::Queued,
                    _ => http::State::Excess,
                })
            );
            if size == Some(4096) {
                assert!(w.body.starts_with(b"HTTP/1.1 200 "));
                assert!(w.body.ends_with(br#"{"bytes":4096,"crc32":"a2912082"}"#));
            } else {
                assert!(w.body.starts_with(b"HTTP/1.1 400 "));
            }
        }
    }

    #[test]
    fn progress_reset_retry_and_boundaries() {
        use http::State::*;
        for (n, crc) in [(1048575usize, 0x04a8505f), (1048576, 0x04d0e435)] {
            let mut t = Tcp::new();
            t.ip = 2;
            t.listen(80, 1460, 1460);
            let mut w = Wire::new();
            let mut s = http::Server::new();
            let mut display = http::Display::default();
            let mut buf = [0; 3072];
            let head =
                format!("POST /probe HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: {n}\r\n\r\n");
            let mut data = head.as_bytes().to_vec();
            data.extend((0..n).map(|i| i as u8));
            w.input(&mut t, 0, 2, &[]);
            let mut seq = 1;
            for chunk in data[..4100].chunks(1400) {
                w.input(&mut t, seq, 16, chunk);
                seq += chunk.len() as u32;
            }
            http::poll(&mut t, &mut w, &mut s, &mut buf, KEY, u32::MAX);
            assert_eq!(
                display.sample(&s, u32::MAX).unwrap().received,
                3072 - head.len()
            );
            http::poll(&mut t, &mut w, &mut s, &mut buf, KEY, 0);
            assert!(display.sample(&s, 498).is_none());
            assert_eq!(display.sample(&s, 499).unwrap().received, 4100 - head.len());
            assert_eq!(display.sample(&s, 1500).unwrap().idle, 1);
            w.input(&mut t, seq, 20, &[]);
            http::poll(&mut t, &mut w, &mut s, &mut buf, KEY, 1501);
            assert_eq!(s.progress.unwrap().state, Disconnected);
            w.input(&mut t, 0, 2, &[]);
            seq = 1;
            for chunk in data.chunks(1400) {
                w.input(&mut t, seq, 16, chunk);
                seq += chunk.len() as u32;
                http::poll(&mut t, &mut w, &mut s, &mut buf, KEY, 1600);
                assert_eq!(s.progress.unwrap().received, seq as usize - 1 - head.len());
            }
            t.poll(&mut w, 1600);
            let p = s.progress.unwrap();
            assert_eq!((p.total, p.state, p.crc), (n, Queued, crc));
            assert!(w
                .body
                .ends_with(format!(r#"{{"bytes":{n},"crc32":"{crc:08x}"}}"#).as_bytes()));
            t.forget_all();
            http::poll(&mut t, &mut w, &mut s, &mut buf, KEY, 2000);
            assert_eq!(s.progress, Some(p));
            assert_eq!(display.sample(&s, 2000), Some(p));
            assert_eq!(display.sample(&s, 5000), None);
        }
    }
}
