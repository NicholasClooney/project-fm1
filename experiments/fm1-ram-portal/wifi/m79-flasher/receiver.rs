// SPDX-License-Identifier: MIT
//! The flasher's receiver. It takes the place of phase35's `receiver.rs` and keeps its calls
//! (`start`, `feed`, `checksum`, `finish`, `abort`), so phase35's `http.rs` drives it unchanged.
//! Routes: `POST /check` (whole .fwsc) and `POST /sector/{id}/{n}` (4096 bytes), as phase3.
//! The phase3 session and engine do the parsing, CRC checks and the sector protocol.
//! Replies stay within 64 bytes (the slot phase35's http.rs reserves).
use crate::guard::Audited;
use crate::upload::Session;

#[allow(unused_imports)]
pub use crate::probe_receiver::{LIMIT, valid_get};

pub struct Flasher<M> {
    session: Session,
    media: M,
    count: usize,
    expected: usize,
    crc: u32,
}

pub type Receiver = Flasher<crate::mode::Chosen>;

impl Receiver {
    pub const fn new() -> Self {
        Flasher::with(crate::mode::media())
    }
}

fn decimal(out: &mut [u8; 40], mut n: u32) -> &[u8] {
    let mut at = out.len();
    loop {
        at -= 1;
        out[at] = b'0' + (n % 10) as u8;
        n /= 10;
        if n == 0 {
            return &out[at..];
        }
    }
}

impl<M: Audited> Flasher<M> {
    pub const fn with(media: M) -> Self {
        Self {
            session: Session::new(),
            media,
            count: 0,
            expected: 0,
            crc: 0,
        }
    }

    pub fn media(&self) -> &M {
        &self.media
    }

    pub fn checksum(&self) -> u32 {
        !self.crc
    }

    pub fn abort(&mut self) {
        self.session.abort();
        self.expected = 0;
        self.count = 0;
    }

    #[inline(never)]
    pub fn start(&mut self, headers: &[u8], key: &[u8; 8]) -> Result<usize, u16> {
        if self.expected != 0 {
            return Err(409);
        }
        if key == b"00000000" {
            return Err(403);
        }
        // Wrong board or unreadable chip: refuse before any request reaches the engine.
        if !crate::mode::chip_ok() {
            return Err(400);
        }
        // A new /check starts a clean audit: the latch and counters belong to one upload.
        let check = headers.starts_with(b"POST /check ");
        if let Err(why) = self.session.start(headers, key) {
            return Err(match why {
                "busy" => 409,
                "invalid length" => 413,
                _ => 400,
            });
        }
        if check {
            self.media.restart();
        }
        self.expected = self.session.remaining();
        self.count = 0;
        self.crc = !0;
        Ok(self.expected)
    }

    pub fn feed(&mut self, bytes: &[u8]) -> Result<(), u16> {
        if self.expected == 0 || bytes.len() > self.expected - self.count {
            self.abort();
            return Err(400);
        }
        if self.session.feed(bytes).is_err() {
            self.abort();
            return Err(400);
        }
        self.crc = crate::wire::update(self.crc, bytes);
        self.count += bytes.len();
        Ok(())
    }

    /// Runs the engine for the request just received and writes the JSON body into `out`.
    #[inline(never)]
    pub fn finish(&mut self, out: &mut [u8]) -> Result<usize, u16> {
        let complete = self.expected != 0 && self.count == self.expected;
        self.expected = 0;
        self.count = 0;
        if !complete {
            self.session.abort();
            return Err(400);
        }
        let mut reply = [0u8; 256];
        let n = self.session.finish(&mut self.media, &mut reply);
        let reply = &reply[..n];
        if !reply.starts_with(b"HTTP/1.1 200 ") {
            return Err(400);
        }
        let body = reply
            .windows(4)
            .position(|w| w == b"\r\n\r\n")
            .map(|i| &reply[i + 4..])
            .and_then(|b| b.strip_suffix(b"}"))
            .ok_or(400u16)?;
        let stats = self.media.stats();
        let (mut a, mut b) = ([0u8; 40], [0u8; 40]);
        let check = body.starts_with(b"{\"id\"");
        let mut end = 0;
        let mut put = |part: &[u8]| -> Result<(), u16> {
            out.get_mut(end..end + part.len())
                .ok_or(400u16)?
                .copy_from_slice(part);
            end += part.len();
            Ok(())
        };
        put(body)?;
        put(if self.media.is_dry() {
            b",\"dry\":true"
        } else {
            b",\"dry\":false"
        })?;
        if !check {
            put(b",\"erased\":")?;
            put(decimal(&mut a, stats.erases))?;
            put(b",\"denied\":")?;
            put(decimal(&mut b, stats.denied))?;
        }
        put(b"}")?;
        Ok(end)
    }
}
