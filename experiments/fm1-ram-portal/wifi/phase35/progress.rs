// SPDX-License-Identifier: MIT
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum State {
    Receiving,
    Reply,
    /// All response bytes accepted by local TCP. Peer delivery is unknown.
    Queued,
    Excess,
    Short,
    Timeout,
    Disconnected,
    ReplyLost,
    ReplyTimeout,
    Error,
}

impl State {
    /// Legacy spelling for local queue completion only.
    #[allow(non_upper_case_globals, dead_code)]
    pub const Done: Self = Self::Queued;
}

#[cfg(test)]
#[test]
fn legacy_done_means_queued() {
    assert_eq!(State::Done, State::Queued);
    assert!(matches!(State::Queued, State::Done));
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Progress {
    pub received: usize,
    pub total: usize,
    pub state: State,
    pub crc: u32,
    pub idle: u32,
    slot: usize,
    conn: u32,
    last_byte: u32,
}

impl Progress {
    #[cfg(test)]
    pub fn test(received: usize, total: usize, state: State) -> Self {
        Self { received, total, state, crc: 0, idle: 0, slot: 0, conn: 1, last_byte: 0 }
    }
    /// The TCP slot and connection number this upload ran on.
    pub fn slot(&self) -> usize {
        self.slot
    }
    pub fn conn(&self) -> u32 {
        self.conn
    }
    fn start(slot: usize, conn: u32, total: usize, ms: u32) -> Self {
        Self {
            slot,
            conn,
            total,
            received: 0,
            state: State::Receiving,
            crc: 0,
            idle: 0,
            last_byte: ms,
        }
    }

    fn lost(&mut self, i: usize, timeout: bool) {
        if self.slot == i {
            self.state = match (self.state, timeout) {
                (State::Receiving, false) => State::Disconnected,
                (State::Receiving, true) => State::Timeout,
                (State::Reply, false) => State::ReplyLost,
                (State::Reply, true) => State::ReplyTimeout,
                (other, _) => other,
            };
        }
    }
}

#[derive(Default)]
pub struct Display {
    shown: Option<Progress>,
    drawn: u32,
    /// The longest blocking redraw (draw plus screen send), in ms.
    pub stall: u32,
}

impl Display {
    /// Keep the longest time the loop spent redrawing, between two clock readings.
    pub fn note_stall(&mut self, start: u32, end: u32) {
        self.stall = self.stall.max(end.wrapping_sub(start));
    }
    // Sample after TCP service. Short-lived Reply may collapse into Queued.
    pub fn sample(&mut self, server: &Server, ms: u32) -> Option<Progress> {
        let mut p = server.progress?;
        if self.shown.is_some() && ms.wrapping_sub(self.drawn) < 500 {
            return None;
        }
        if p.state == State::Receiving {
            p.idle = ms.wrapping_sub(p.last_byte) / 1000;
        }
        if self.shown == Some(p) {
            return None;
        }
        self.shown = Some(p);
        self.drawn = ms;
        Some(p)
    }
}

/// The TCP counters worth reading after a failed upload (copied from the device stack's stats).
#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
pub struct Counters {
    pub seg_in: u32,
    pub seg_out: u32,
    pub retransmits: u32,
    pub timeouts: u32,
    pub fast: u32,
    pub dropped_order: u32,
    pub held: u32,
    pub bad_sum: u32,
    pub resets_out: u32,
    pub evicted: u32,
}

impl Counters {
    /// The counters accrued since `base`, so each transfer reads from zero (wrapping, as the device counters do).
    pub fn since(self, base: Counters) -> Counters {
        Counters {
            seg_in: self.seg_in.wrapping_sub(base.seg_in),
            seg_out: self.seg_out.wrapping_sub(base.seg_out),
            retransmits: self.retransmits.wrapping_sub(base.retransmits),
            timeouts: self.timeouts.wrapping_sub(base.timeouts),
            fast: self.fast.wrapping_sub(base.fast),
            dropped_order: self.dropped_order.wrapping_sub(base.dropped_order),
            held: self.held.wrapping_sub(base.held),
            bad_sum: self.bad_sum.wrapping_sub(base.bad_sum),
            resets_out: self.resets_out.wrapping_sub(base.resets_out),
            evicted: self.evicted.wrapping_sub(base.evicted),
        }
    }
}

/// What the reply direction of the upload connection looked like at the last sample.
#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
pub struct TxDetail {
    /// Reply bytes the phone acknowledged.
    pub acked: u32,
    /// Reply bytes still unacknowledged or unsent.
    pub unacked: u32,
    pub fin_sent: bool,
    pub fin_acked: bool,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum End {
    /// The user pressed REC.
    Rec,
    /// The access point sent the device away.
    WifiLost,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Summary {
    pub progress: Option<Progress>,
    pub counters: Counters,
    pub tx: Option<TxDetail>,
    pub stall_ms: u32,
    pub end: End,
}

/// A short text row, built without allocation.
#[derive(Clone, Copy)]
pub struct Row {
    b: [u8; 320],
    n: usize,
}
impl Row {
    pub fn new() -> Self {
        Self { b: [0; 320], n: 0 }
    }
    pub fn put(&mut self, s: &[u8]) -> &mut Self {
        let k = s.len().min(self.b.len() - self.n);
        self.b[self.n..self.n + k].copy_from_slice(&s[..k]);
        self.n += k;
        self
    }
    pub fn num(&mut self, v: u32) -> &mut Self {
        let mut tmp = [0u8; 10];
        let (mut k, mut u) = (0, v);
        loop {
            tmp[k] = b'0' + (u % 10) as u8;
            k += 1;
            u /= 10;
            if u == 0 {
                break;
            }
        }
        tmp[..k].reverse();
        self.put(&tmp[..k])
    }
    pub fn text(&self) -> &[u8] {
        &self.b[..self.n]
    }
}

fn seq_after(a: u32, b: u32) -> bool {
    (a.wrapping_sub(b) as i32) > 0
}

/// Reply-direction counters from a connection's sequence numbers. The SYN uses one number before the reply, and a
/// queued FIN uses `fin_seq`.
pub fn tx_view(iss: u32, snd_una: u32, snd_max: u32, tx_len: u32, fin_queued: bool, fin_seq: u32) -> TxDetail {
    let fin_acked = fin_queued && seq_after(snd_una, fin_seq);
    let fin_sent = fin_queued && seq_after(snd_max, fin_seq);
    TxDetail {
        acked: snd_una.wrapping_sub(iss.wrapping_add(1)).wrapping_sub(fin_acked as u32),
        unacked: tx_len,
        fin_sent,
        fin_acked,
    }
}

/// Whether the upload and its reply finished cleanly, judged on the device. The device cannot compare the CRC with
/// the file (the browser does that); it only knows every declared byte was consumed and the receipt was built.
pub fn verdict(s: &Summary) -> &'static [u8] {
    let Some(p) = s.progress else {
        return b"result FAIL no upload";
    };
    match p.state {
        State::Receiving if s.end == End::WifiLost => b"result FAIL wifi lost",
        State::Receiving => b"result FAIL aborted",
        State::Timeout => b"result FAIL rx timeout",
        State::Short => b"result FAIL short rx",
        State::Disconnected => b"result FAIL tcp lost",
        State::Excess => b"result FAIL excess data",
        State::Error => b"result FAIL rx error",
        _ if p.received != p.total => b"result FAIL short rx",
        State::Reply => b"result FAIL reply not queued",
        State::ReplyLost => b"result FAIL reply lost",
        State::ReplyTimeout => b"result FAIL reply tx timeout",
        State::Queued => match s.tx {
            None => b"result FAIL no reply data",
            Some(t) if t.unacked != 0 => b"result FAIL reply unacked",
            Some(t) if !t.fin_acked => b"result FAIL fin unacked",
            Some(_) => b"result OK",
        },
    }
}

pub const ROWS: usize = 11;

impl Summary {
    /// Screen rows, at most two counters each so even the largest numbers fit 228 px of the small face.
    pub fn rows(&self) -> [Row; ROWS] {
        let c = &self.counters;
        let mut r = [Row::new(); ROWS];
        r[0].put(verdict(self));
        r[1].put(b"in ").num(c.seg_in).put(b" out ").num(c.seg_out);
        r[2].put(b"rtx ").num(c.retransmits).put(b" tmo ").num(c.timeouts);
        r[3].put(b"fast ").num(c.fast).put(b" ooo ").num(c.dropped_order);
        r[4].put(b"held ").num(c.held).put(b" sum ").num(c.bad_sum);
        r[5].put(b"rst ").num(c.resets_out).put(b" evict ").num(c.evicted);
        r[6].put(b"stall ").num(self.stall_ms).put(b" ms");
        match self.tx {
            Some(t) => {
                r[7].put(b"reply acked ").num(t.acked);
                r[8].put(b"reply left ").num(t.unacked);
                r[9].put(b"fin sent ").num(t.fin_sent as u32).put(b" acked ").num(t.fin_acked as u32);
            }
            None => {
                r[7].put(b"no reply sent");
            }
        }
        r[10].put(match self.end {
            End::Rec => b"end REC" as &[u8],
            End::WifiLost => b"end WiFi lost",
        });
        r
    }

    /// One line for the RAM log.
    pub fn log_line(&self) -> Row {
        let c = &self.counters;
        let mut r = Row::new();
        r.put(b"tcp in=").num(c.seg_in).put(b" out=").num(c.seg_out).put(b" rtx=").num(c.retransmits)
            .put(b" tmo=").num(c.timeouts).put(b" fast=").num(c.fast).put(b" ooo=").num(c.dropped_order)
            .put(b" held=").num(c.held).put(b" sum=").num(c.bad_sum).put(b" rst=").num(c.resets_out)
            .put(b" ev=").num(c.evicted).put(b" stall=").num(self.stall_ms);
        if let Some(t) = self.tx {
            r.put(b" txa=").num(t.acked).put(b" txu=").num(t.unacked).put(b" fin=")
                .num(t.fin_sent as u32).num(t.fin_acked as u32);
        }
        r.put(match self.end {
            End::Rec => b" end=rec" as &[u8],
            End::WifiLost => b" end=lost",
        });
        r.put(b" ").put(verdict(self));
        r
    }
}
