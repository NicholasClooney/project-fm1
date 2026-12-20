// SPDX-License-Identifier: MIT
use super::{
    receiver::{valid_get, Receiver, LIMIT},
    tcp,
};
include!("progress.rs");
const PAGE: &[u8] = include_bytes!("index.html");
const COMMON: &[u8] = b"\r\nConnection: close\r\nCache-Control: no-store\r\nContent-Type: ";
const HTML: &[u8] = b"text/html; charset=utf-8\r\nContent-Length: ";
const JSON: &[u8] = b"application/json\r\nContent-Length: ";

#[derive(Clone, Copy)]
enum Stage {
    Headers(usize),
    Body(usize),
    Reply(u16, usize),
    Done,
}
#[derive(Clone, Copy)]
struct Slot {
    id: u32,
    last: u32,
    stage: Stage,
    json: [u8; 64],
    len: usize,
    /// The receipt again, for the response headers: bytes consumed and their CRC32.
    bytes: u32,
    crc: u32,
}
const EMPTY: Slot = Slot {
    id: 0,
    last: 0,
    stage: Stage::Headers(0),
    json: [0; 64],
    len: 0,
    bytes: 0,
    crc: 0,
};
pub struct Server {
    slots: [Slot; tcp::CONNS],
    owner: Option<usize>,
    rx: Receiver,
    next: usize,
    pub progress: Option<Progress>,
}
impl Server {
    pub const fn new() -> Self {
        Self {
            slots: [EMPTY; tcp::CONNS],
            owner: None,
            rx: Receiver::new(),
            next: 0,
            progress: None,
        }
    }
    fn release(&mut self, i: usize) {
        if self.owner == Some(i) {
            self.rx.abort();
            self.owner = None;
        }
    }
    fn ingest(
        &mut self,
        i: usize,
        data: &[u8],
        available: usize,
        last_slice: bool,
        ms: u32,
        key: &[u8; 8],
    ) -> Result<Stage, u16> {
        let mut bytes = data;
        let left = match self.slots[i].stage {
            Stage::Headers(_) => {
                let Some(pos) = data.windows(4).position(|s| s == b"\r\n\r\n") else {
                    return if data.len() >= LIMIT || last_slice {
                        Err(400)
                    } else {
                        Ok(Stage::Headers(data.len()))
                    };
                };
                let end = pos + 4;
                if end > LIMIT {
                    return Err(400);
                }
                let (head, body) = data.split_at(end);
                if head.starts_with(b"GET / HTTP/1.1\r\n") {
                    return if available == end && valid_get(head) {
                        Ok(Stage::Reply(200, 0))
                    } else {
                        Err(400)
                    };
                }
                if self.owner.is_some() {
                    return Err(409);
                }
                let length = self.rx.start(head, key)?;
                self.owner = Some(i);
                self.progress = Some(Progress::start(i, self.slots[i].id, length, ms));
                bytes = body;
                length
            }
            Stage::Body(left) => left,
            _ => unreachable!(),
        };
        let p = self.progress.as_mut().unwrap();
        if available - data.len() + bytes.len() > left {
            p.state = State::Excess;
            return Err(400);
        }
        if !bytes.is_empty() {
            self.rx.feed(bytes)?;
            p.received += bytes.len();
            p.last_byte = ms;
        }
        let remaining = left - bytes.len();
        if remaining == 0 {
            let slot = &mut self.slots[i];
            p.crc = self.rx.checksum();
            slot.len = self.rx.finish(&mut slot.json)?;
            slot.bytes = p.received as u32;
            slot.crc = p.crc;
            p.state = State::Reply;
            Ok(Stage::Reply(200, 0))
        } else if last_slice {
            p.state = State::Short;
            Err(400)
        } else {
            Ok(Stage::Body(remaining))
        }
    }
}

fn decimal(mut n: usize, buf: &mut [u8; 10]) -> &[u8] {
    let mut start = buf.len();
    loop {
        start -= 1;
        buf[start] = b'0' + (n % 10) as u8;
        n /= 10;
        if n == 0 {
            return &buf[start..];
        }
    }
}

fn send(
    t: &mut tcp::Tcp,
    w: &mut dyn tcp::Wire,
    i: usize,
    s: &mut Slot,
    code: u16,
    mut cursor: usize,
    ms: u32,
) {
    let status: &[u8] = match code {
        200 => b"HTTP/1.1 200 OK",
        403 => b"HTTP/1.1 403 Forbidden",
        409 => b"HTTP/1.1 409 Conflict",
        404 => b"HTTP/1.1 404 Not Found",
        413 => b"HTTP/1.1 413 Content Too Large",
        411 => b"HTTP/1.1 411 Length Required",
        _ => b"HTTP/1.1 400 Bad Request",
    };
    let page = code == 200 && s.len == 0;
    let body = if page { PAGE } else { &s.json[..s.len] };
    // Recreate identical header bytes on every short-write retry.
    let mut digits = [0; 10];
    // A receipt also goes in the headers, so the page can confirm it from the
    // headers alone, whatever its browser does with the body.
    let receipt = code == 200 && !page;
    let mut count = [0; 10];
    let mut hex = *b"00000000";
    let mut crc = s.crc;
    for digit in hex.iter_mut().rev() {
        *digit = b"0123456789abcdef"[(crc & 15) as usize];
        crc >>= 4;
    }
    let none: &[u8] = b"";
    let mut skip = cursor;
    for part in [
        status,
        COMMON,
        if page { HTML } else { JSON },
        decimal(body.len(), &mut digits),
        if receipt { b"\r\nX-FM1-Bytes: " } else { none },
        if receipt { decimal(s.bytes as usize, &mut count) } else { none },
        if receipt { b"\r\nX-FM1-CRC32: " } else { none },
        if receipt { &hex } else { none },
        b"\r\n\r\n",
        body,
    ] {
        if skip >= part.len() {
            skip -= part.len();
            continue;
        }
        let rest = &part[skip..];
        let n = t.write(i, rest);
        if n != 0 {
            s.last = ms;
        }
        cursor += n;
        if n < rest.len() {
            s.stage = Stage::Reply(code, cursor);
            return;
        }
        skip = 0;
    }
    t.close(w, i);
    s.stage = Stage::Done;
}

pub fn poll(
    t: &mut tcp::Tcp,
    w: &mut dyn tcp::Wire,
    s: &mut Server,
    buf: &mut [u8],
    key: &[u8; 8],
    ms: u32,
) {
    // Reclaim stale owners before either slot can claim the receiver.
    for i in 0..tcp::CONNS {
        let id = t.conn(i);
        if s.slots[i].id != id {
            if let Some(p) = &mut s.progress {
                p.lost(i, false);
            }
            s.release(i);
            s.slots[i] = Slot {
                id,
                last: ms,
                ..EMPTY
            };
        } else if id != 0
            && !matches!(s.slots[i].stage, Stage::Done)
            && ms.wrapping_sub(s.slots[i].last) >= 10000
        {
            s.release(i);
            if let Some(p) = &mut s.progress {
                p.lost(i, true);
            }
            t.abort(w, i);
            s.slots[i].stage = Stage::Done;
        }
    }
    let mut read = false;
    let first = s.next;
    for j in 0..tcp::CONNS {
        let i = (first + j) % tcp::CONNS;
        let slot = s.slots[i];
        if slot.id == 0 {
            continue;
        }
        if matches!(slot.stage, Stage::Headers(_) | Stage::Body(_)) && !read {
            let available = t.avail(i);
            // A FIN can arrive after we peeked an incomplete header.
            // TCP's eof() remains false until every buffered byte is taken.
            let fin = t.peer_fin(i);
            if matches!(slot.stage, Stage::Headers(n) if n == available) && !fin {
                continue;
            }
            if available == 0 && !t.eof(i) {
                continue;
            }
            let n = t.peek(i, 0, &mut buf[..3072]);
            read = true;
            s.next = (i + 1) % tcp::CONNS;
            let stage = s
                .ingest(i, &buf[..n], available, fin && n == available, ms, key)
                .unwrap_or_else(|e| Stage::Reply(e, 0));
            if !matches!(stage, Stage::Headers(_)) {
                t.take(i, n);
            }
            if matches!(stage, Stage::Reply(..)) {
                if s.owner == Some(i) {
                    let p = s.progress.as_mut().unwrap();
                    if p.state == State::Receiving {
                        p.state = State::Error;
                    }
                }
                s.release(i);
            }
            s.slots[i].stage = stage;
            s.slots[i].last = ms;
        }
        if let Stage::Reply(code, cursor) = s.slots[i].stage {
            send(t, w, i, &mut s.slots[i], code, cursor, ms);
            if let Some(p) = &mut s.progress {
                if p.slot == i && p.state == State::Reply && matches!(s.slots[i].stage, Stage::Done)
                {
                    p.state = State::Queued;
                }
            }
        }
    }
}
