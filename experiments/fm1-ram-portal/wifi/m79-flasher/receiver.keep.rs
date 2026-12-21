// SPDX-License-Identifier: MIT
//! The flasher's receiver. It takes the place of phase35's `receiver.rs` and keeps its calls
//! (`start`, `feed`, `checksum`, `finish`, `abort`), so phase35's `http.rs` drives it unchanged.
//! Routes: `POST /check` (whole .fwsc) and `POST /sector/{id}/{n}` (4096 bytes), as phase3.
//! The phase3 session and engine do the parsing, CRC checks and the sector protocol.
//! Replies stay within 64 bytes (the slot phase35's http.rs reserves).
//!
//! KEEP VARIANT of receiver.rs (M81): the package SHA-256 is taken while it streams in; at the
//! end of `/check` it is looked up in the placement table (`keep_table`). No placement refuses the
//! upload (409) unless the request carries `X-FM1-Keep: lose` (the user accepted losing the
//! flasher). The reply gains `"keep":1` (placed) or `"keep":0` (loss accepted). When the last
//! sector is done, the flasher writes its own file to the placed slot and the reply gains
//! `"kept":N`: 1 written and verified, 0 none (loss accepted), 2 write or verify failed (the
//! flasher at its old slot is untouched), 3 the running image is not a clean copy (nothing written).
use crate::guard::{Keepable, Range};
use crate::keep::{self, Sha256, Why};
use crate::upload::Session;

#[allow(unused_imports)]
pub use crate::probe_receiver::{LIMIT, valid_get};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Keep {
    Idle,
    Slot(u32),
    Lose,
}

pub struct Flasher<M> {
    session: Session,
    media: M,
    count: usize,
    expected: usize,
    crc: u32,
    sha: Sha256,
    hashing: bool,
    lose: bool,
    keep: Keep,
    buf: [u8; 4096],
}

/// `X-FM1-Keep: lose` among the headers.
fn accepts_loss(headers: &[u8]) -> bool {
    headers.split(|&b| b == b'\n').any(|line| {
        let line = line.strip_suffix(b"\r").unwrap_or(line);
        match line.iter().position(|&c| c == b':') {
            Some(i) => {
                line[..i].eq_ignore_ascii_case(b"x-fm1-keep")
                    && line[i + 1..].trim_ascii().eq_ignore_ascii_case(b"lose")
            }
            None => false,
        }
    })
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

impl<M: Keepable> Flasher<M> {
    pub const fn with(media: M) -> Self {
        Self {
            session: Session::new(),
            media,
            count: 0,
            expected: 0,
            crc: 0,
            sha: Sha256::new(),
            hashing: false,
            lose: false,
            keep: Keep::Idle,
            buf: [0; 4096],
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
        self.hashing = check;
        if check {
            self.media.restart();
            self.sha = Sha256::new();
            self.lose = accepts_loss(headers);
            self.keep = Keep::Idle;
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
        if self.hashing {
            self.sha.update(bytes);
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
        let check = body.starts_with(b"{\"id\"");
        if check {
            let sha = core::mem::replace(&mut self.sha, Sha256::new()).finish();
            self.keep = match crate::keep_table::lookup(&sha) {
                Some(slot) => Keep::Slot(slot),
                None if self.lose => Keep::Lose,
                None => {
                    self.session.abort();
                    return Err(409);
                }
            };
        }
        let erases = self.media.stats().erases;
        let kept = if !check && body.starts_with(b"{\"done\":true") { Some(self.keep_now()) } else { None };
        let stats = self.media.stats();
        let (mut a, mut b) = ([0u8; 40], [0u8; 40]);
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
            put(decimal(&mut a, erases))?;
            put(b",\"denied\":")?;
            put(decimal(&mut b, stats.denied))?;
        }
        if check {
            put(if self.keep == Keep::Lose { b",\"keep\":0" } else { b",\"keep\":1" })?;
        } else if let Some(n) = kept {
            put(b",\"kept\":")?;
            put(decimal(&mut a, n as u32))?;
        }
        put(b"}")?;
        Ok(end)
    }

    /// The self-write after the last sector. 1 done, 0 nothing to do, 2 failed, 3 refused.
    #[inline(never)]
    fn keep_now(&mut self) -> u8 {
        let slot = match core::mem::replace(&mut self.keep, Keep::Idle) {
            Keep::Slot(slot) => slot,
            _ => return 0,
        };
        let sectors = crate::keep_table::SECTORS;
        if !self.media.open_keep(Range::new(slot, slot + sectors * 4096)) {
            return 3;
        }
        let src = crate::keep_env::source();
        let cfg = crate::keep_env::config();
        let result = keep::write_self(&src, slot, sectors, cfg.as_ref(), &mut self.media, &mut self.buf);
        self.media.close_keep();
        match result {
            Ok(()) => 1,
            Err(Why::Image) | Err(Why::Slot) => 3,
            Err(_) => 2,
        }
    }
}
