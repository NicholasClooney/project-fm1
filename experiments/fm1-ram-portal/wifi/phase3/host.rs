// SPDX-License-Identifier: MIT
#[path = "core.rs"]
mod install;
mod sim;
mod upload;

use std::{
    io::{self, Read, Write},
    net::TcpListener,
    sync::Mutex,
    time::Duration,
};
use upload::{HEADER_LIMIT, Session};

static SESSION: Mutex<Session> = Mutex::new(Session::new());
const PAGE: &[u8] = include_bytes!("index.html");

fn receive(
    stream: &mut impl Read,
    session: &mut Session,
    media: &mut impl install::Media,
    out: &mut [u8],
) -> io::Result<usize> {
    let mut buf = [0; HEADER_LIMIT];
    let mut used = 0;
    let end = loop {
        let n = stream.read(&mut buf[used..])?;
        if n == 0 {
            return Ok(upload::reject(out));
        }
        used += n;
        if let Some(i) = buf[..used].windows(4).position(|w| w == b"\r\n\r\n") {
            break i + 4;
        }
        if used == HEADER_LIMIT {
            return Ok(upload::reject(out));
        }
    };
    if session.start(&buf[..end], b"TEST_123").is_err() || session.feed(&buf[end..used]).is_err() {
        return Ok(upload::reject(out));
    }
    while session.remaining() > 0 {
        let n = stream.read(&mut buf)?;
        if n == 0 || session.feed(&buf[..n]).is_err() {
            return Ok(upload::reject(out));
        }
    }
    Ok(session.finish(media, out))
}

fn serve(mut stream: impl Read + Write, media: &Mutex<impl install::Media>) -> io::Result<()> {
    // Don't reserve the receiver for speculative browser connections.
    let mut first = [0];
    stream.read_exact(&mut first)?;
    if first[0] == b'G' {
        let mut request = Vec::new();
        for byte in Read::by_ref(&mut stream).bytes().take(HEADER_LIMIT - 1) {
            request.push(byte?);
            if request.ends_with(b"\r\n\r\n") {
                break;
            }
        }
        if request.starts_with(b"ET / HTTP/1.1\r\n") && request.ends_with(b"\r\n\r\n") {
            stream.write_all(b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nConnection: close\r\n\r\n")?;
            return stream.write_all(PAGE);
        }
        return stream.write_all(b"HTTP/1.1 404 Not Found\r\nConnection: close\r\n\r\n");
    }
    let Ok(mut session) = SESSION.try_lock() else {
        return stream.write_all(b"HTTP/1.1 409 Conflict\r\nConnection: close\r\n\r\n");
    };
    let mut out = [0; 512];
    let result = receive(
        &mut first.as_slice().chain(&mut stream),
        &mut session,
        &mut *media.lock().unwrap(),
        &mut out,
    );
    let sent = result.and_then(|n| stream.write_all(&out[..n]));
    if sent.is_err() || !out.starts_with(b"HTTP/1.1 200 ") {
        session.abort()
    }
    sent
}

fn main() -> io::Result<()> {
    let listener = TcpListener::bind((
        "127.0.0.1",
        std::env::args()
            .nth(1)
            .map_or(18373, |s| s.parse().unwrap()),
    ))?;
    let media = &*Box::leak(Box::new(Mutex::new(sim::Flash::new())));
    println!("http://{}/#TEST_123", listener.local_addr()?);
    for stream in listener.incoming() {
        let stream = stream?;
        std::thread::spawn(move || {
            let timeout = Some(Duration::from_secs(10));
            if stream.set_read_timeout(timeout).is_ok() && stream.set_write_timeout(timeout).is_ok()
            {
                let mut stream = stream;
                let _ = serve(&mut stream, media);
                // Deliver errors even when a rejected request still has pending bytes.
                let _ = stream.shutdown(std::net::Shutdown::Write);
                let _ = io::copy(&mut stream.take(1 << 21), &mut io::sink());
            }
        });
    }
    Ok(())
}

#[cfg(test)]
mod http_tests;
