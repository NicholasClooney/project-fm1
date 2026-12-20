// SPDX-License-Identifier: MIT
// One owner at a time. Transport calls abort on EOF, timeout or failed send.
use crate::install::{Engine, Media};

pub const HEADER_LIMIT: usize = 2048;
const SECTOR: usize = 4096;
enum Request {
    Idle,
    Check,
    Sector,
}

pub struct Session {
    engine: Engine,
    sector: [u8; SECTOR],
    request: Request,
    remaining: usize,
    id: u32,
    next: u32,
    ready: bool,
}

fn number(s: &[u8]) -> Option<u32> {
    if s.is_empty() {
        return None;
    }
    s.iter().try_fold(0u32, |n, &d| {
        if !d.is_ascii_digit() {
            return None;
        }
        n.checked_mul(10)?.checked_add((d - b'0') as u32)
    })
}

fn parse<'a>(headers: &'a [u8], key: &[u8; 8]) -> Option<(&'a [u8], u32)> {
    if headers.len() > HEADER_LIMIT || !headers.ends_with(b"\r\n\r\n") {
        return None;
    }
    let mut lines = headers[..headers.len() - 3].split(|&b| b == b'\n');
    let path = lines
        .next()?
        .strip_prefix(b"POST ")?
        .strip_suffix(b" HTTP/1.1\r")?;
    let mut auth = false;
    let mut length = None;
    for line in lines {
        let line = line.strip_suffix(b"\r")?;
        let colon = line.iter().position(|&b| b == b':')?;
        let name = &line[..colon];
        let value = &line[colon + 1..];
        if name.is_empty()
            || !name.iter().all(|b| b.is_ascii_alphanumeric() || *b == b'-')
            || !value
                .iter()
                .all(|b| b.is_ascii_graphic() || *b == b' ' || *b == b'\t')
        {
            return None;
        }
        if name.eq_ignore_ascii_case(b"x-fm1") {
            if auth || value.trim_ascii() != key {
                return None;
            }
            auth = true;
        } else if name.eq_ignore_ascii_case(b"content-length") {
            if length.is_some() {
                return None;
            }
            length = Some(number(value.trim_ascii())?);
        } else if name.eq_ignore_ascii_case(b"transfer-encoding") {
            return None;
        }
    }
    auth.then_some((path, length?))
}

impl Session {
    pub const fn new() -> Self {
        Self {
            engine: Engine::new(),
            sector: [0; SECTOR],
            request: Request::Idle,
            remaining: 0,
            id: 0,
            next: 0,
            ready: false,
        }
    }
    pub fn abort(&mut self) {
        self.request = Request::Idle;
        self.remaining = 0;
        self.ready = false;
    }
    pub fn remaining(&self) -> usize {
        self.remaining
    }
    pub fn start(&mut self, headers: &[u8], key: &[u8; 8]) -> Result<(), &'static str> {
        if !matches!(self.request, Request::Idle) {
            return Err("busy");
        }
        let ready = self.ready;
        self.abort();
        let (path, len) = parse(headers, key).ok_or("invalid headers or key")?;
        if path == b"/check" {
            if len == 0 || len > 2 * 1024 * 1024 {
                return Err("invalid length");
            }
            self.id = self.id.checked_add(1).ok_or("session exhausted")?;
            self.engine.begin(len, 0x856014, 1 << 20)?;
            self.next = 0;
            self.request = Request::Check;
        } else {
            let mut parts = path
                .strip_prefix(b"/sector/")
                .ok_or("unknown route")?
                .split(|&b| b == b'/');
            if !ready
                || len != 4096
                || parts.next().and_then(number) != Some(self.id)
                || parts.next().and_then(number) != Some(self.next)
                || parts.next().is_some()
            {
                return Err("invalid sector request");
            }
            self.request = Request::Sector;
        }
        self.remaining = len as usize;
        Ok(())
    }
    pub fn feed(&mut self, data: &[u8]) -> Result<(), &'static str> {
        if data.len() > self.remaining {
            self.abort();
            return Err("body overflow");
        }
        match self.request {
            Request::Idle => return Err("inactive"),
            Request::Check => {
                if let Err(e) = self.engine.feed(data) {
                    self.abort();
                    return Err(e);
                }
            }
            Request::Sector => {
                let at = SECTOR - self.remaining;
                self.sector[at..at + data.len()].copy_from_slice(data);
            }
        }
        self.remaining -= data.len();
        Ok(())
    }

    pub fn finish(&mut self, media: &mut impl Media, out: &mut [u8]) -> usize {
        if self.remaining != 0 || out.len() < 192 {
            self.abort();
            return reject(out);
        }
        let mut reply = Reply(out, 0);
        reply.add(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n");
        self.ready = match core::mem::replace(&mut self.request, Request::Idle) {
            Request::Check => {
                let Ok(plan) = self.engine.finish() else {
                    return reject(out);
                };
                reply.add(b"{\"id\":");
                reply.num(self.id);
                reply.add(b",\"first\":");
                reply.num(plan.first);
                reply.add(b",\"count\":");
                reply.num(plan.count);
                reply.add(b"}");
                true
            }
            Request::Sector => {
                let Ok(done) = self.engine.apply(self.next, &self.sector, media) else {
                    return reject(out);
                };
                self.next += 1;
                reply.add(if done {
                    b"{\"done\":true}"
                } else {
                    b"{\"done\":false}"
                });
                !done
            }
            Request::Idle => {
                self.abort();
                return reject(out);
            }
        };
        reply.1
    }
}

pub fn reject(out: &mut [u8]) -> usize {
    let msg = b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\nContent-Length: 0\r\n\r\n";
    if out.len() < msg.len() {
        return 0;
    }
    out[..msg.len()].copy_from_slice(msg);
    msg.len()
}

// Avoid pulling in formatting machinery on the sizing target.
struct Reply<'a>(&'a mut [u8], usize);
impl Reply<'_> {
    fn add(&mut self, b: &[u8]) {
        self.0[self.1..self.1 + b.len()].copy_from_slice(b);
        self.1 += b.len();
    }
    fn num(&mut self, mut n: u32) {
        let start = self.1;
        loop {
            self.add(&[b'0' + (n % 10) as u8]);
            n /= 10;
            if n == 0 {
                break;
            }
        }
        self.0[start..self.1].reverse();
    }
}
