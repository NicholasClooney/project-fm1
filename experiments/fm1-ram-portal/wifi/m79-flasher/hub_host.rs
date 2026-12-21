// SPDX-License-Identifier: MIT
//! Host for the Hub-picker browser test: the flasher's real receiver, guard, session and engine
//! on a 1 MiB RAM flash, behind the phase3 loopback HTTP shell. No device, no Wi-Fi.
//! `hub_host <port> <page.html> <dry|write>`; prints `http://127.0.0.1:PORT/#TEST_123`.
//! In `write` mode `GET /flash` returns the flash bytes, so a test can compare them.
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
mod mode {
    pub type Chosen = crate::guard::Guard<crate::Raw>;
    pub const fn media() -> Chosen {
        crate::guard::Guard::new(crate::Raw::empty(), crate::guard::Policy::SLEEP3)
    }
    pub fn chip_ok() -> bool {
        true
    }
}

use guard::{Audited, Backend, DryRun, Guard, Policy};
use install::Media;
use receiver::Flasher;
use std::{
    io::{self, Read, Write},
    net::TcpListener,
    sync::{Arc, Mutex},
    time::Duration,
};

pub struct Raw {
    bytes: Vec<u8>,
}
impl Raw {
    pub const fn empty() -> Self {
        Self { bytes: Vec::new() }
    }
    fn filled() -> Self {
        Self { bytes: vec![0xa5; 1 << 20] }
    }
}
impl Media for Raw {
    fn erase(&mut self, at: u32) -> bool {
        self.bytes[at as usize..at as usize + 4096].fill(0xff);
        true
    }
    fn program(&mut self, at: u32, data: &[u8]) -> bool {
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

const KEY: &[u8; 8] = b"TEST_123";
const LIMIT: usize = upload::HEADER_LIMIT;

fn serve<M: Audited>(
    mut stream: impl Read + Write,
    page: &[u8],
    flasher: &Mutex<Flasher<M>>,
    dump: &dyn Fn(&Flasher<M>) -> Vec<u8>,
) -> io::Result<()> {
    let mut head = Vec::new();
    for byte in Read::by_ref(&mut stream).bytes().take(LIMIT) {
        head.push(byte?);
        if head.ends_with(b"\r\n\r\n") {
            break;
        }
    }
    if head.starts_with(b"GET / ") {
        stream.write_all(b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nConnection: close\r\n\r\n")?;
        return stream.write_all(page);
    }
    if head.starts_with(b"GET /flash ") {
        let bytes = dump(&flasher.lock().unwrap());
        stream.write_all(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n")?;
        return stream.write_all(&bytes);
    }
    let Ok(mut r) = flasher.try_lock() else {
        return stream.write_all(b"HTTP/1.1 409 Conflict\r\nConnection: close\r\n\r\n");
    };
    let result = (|| -> Result<Vec<u8>, u16> {
        if head.len() > LIMIT || !head.ends_with(b"\r\n\r\n") {
            return Err(400);
        }
        let mut want = r.start(&head, KEY)?;
        let mut buf = [0u8; 4096];
        while want > 0 {
            let n = stream.read(&mut buf[..want.min(4096)]).map_err(|_| 400u16)?;
            if n == 0 {
                r.abort();
                return Err(400);
            }
            r.feed(&buf[..n])?;
            want -= n;
        }
        let mut out = [0u8; 64];
        let n = r.finish(&mut out)?;
        Ok(out[..n].to_vec())
    })();
    match result {
        Ok(body) => {
            write!(stream, "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", body.len())?;
            stream.write_all(&body)
        }
        Err(code) => write!(stream, "HTTP/1.1 {code} Error\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"),
    }
}

fn run<M: Audited + Send + 'static>(
    listener: TcpListener,
    page: Vec<u8>,
    flasher: Flasher<M>,
    dump: fn(&Flasher<M>) -> Vec<u8>,
) -> io::Result<()> {
    let flasher = Arc::new(Mutex::new(flasher));
    let page = Arc::new(page);
    for stream in listener.incoming() {
        let (stream, flasher, page) = (stream?, flasher.clone(), page.clone());
        std::thread::spawn(move || {
            let t = Some(Duration::from_secs(10));
            if stream.set_read_timeout(t).is_ok() && stream.set_write_timeout(t).is_ok() {
                let mut stream = stream;
                let _ = serve(&mut stream, &page, &flasher, &dump);
                let _ = stream.shutdown(std::net::Shutdown::Write);
                let _ = io::copy(&mut stream.take(1 << 21), &mut io::sink());
            }
        });
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let args: Vec<String> = std::env::args().collect();
    let listener = TcpListener::bind(("127.0.0.1", args[1].parse().unwrap()))?;
    let page = std::fs::read(&args[2])?;
    println!("http://{}/#TEST_123", listener.local_addr()?);
    if args[3] == "write" {
        let f = Flasher::with(Guard::new(Raw::filled(), Policy::SLEEP3));
        run(listener, page, f, |f| f.media().inner().bytes.clone())
    } else {
        let f = Flasher::with(Guard::new(DryRun::new(Raw::filled()), Policy::SLEEP3));
        run(listener, page, f, |f| f.media().inner().chip().bytes.clone())
    }
}
