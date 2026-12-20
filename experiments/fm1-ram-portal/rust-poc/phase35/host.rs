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
        pub rx: Vec<u8>,
        pub tx: Vec<u8>,
        pub eof: bool,
        pub closed: bool,
    }
    #[derive(Default)]
    pub struct Tcp(pub [Slot; CONNS], pub usize);
    impl Tcp {
        pub fn conn(&self, i: usize) -> u32 {
            self.0[i].id
        }
        pub fn peek(&self, i: usize, off: usize, b: &mut [u8]) -> usize {
            let src = &self.0[i].rx[off..];
            let n = b.len().min(src.len());
            b[..n].copy_from_slice(&src[..n]);
            n
        }
        pub fn take(&mut self, i: usize, n: usize) {
            self.0[i].rx.drain(..n);
        }
        pub fn avail(&self, i: usize) -> usize {
            self.0[i].rx.len()
        }
        pub fn eof(&self, i: usize) -> bool {
            self.0[i].eof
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
    let mut t = tcp::Tcp(Default::default(), 113);
    let mut server = http::Server::new();
    let start = std::time::Instant::now();
    let mut id = 0u32;
    let mut buf = [0; 3072];
    loop {
        for (sock, slot) in sockets.iter_mut().zip(&mut t.0) {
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
            if !slot.closed && !slot.eof && slot.rx.len() < 8192 {
                let cap = buf.len().min(8192 - slot.rx.len());
                match stream.read(&mut buf[..cap]) {
                    Ok(0) => slot.eof = true,
                    Ok(n) => slot.rx.extend_from_slice(&buf[..n]),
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
            if slot.id == 0 || (slot.closed && slot.tx.is_empty()) {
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
            rx: data.to_vec(),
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
            t.0[0].rx.extend_from_slice(&data[split..]);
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
            t.0[0].eof = true;
            let mut s = http::Server::new();
            assert!(reply(&mut t, &mut s, 0, 0).starts_with("HTTP/1.1 400 "));
            t.0[0] = slot(2, &request());
            assert!(reply(&mut t, &mut s, 0, 1).ends_with(RECEIPT));
        }
    }
}
