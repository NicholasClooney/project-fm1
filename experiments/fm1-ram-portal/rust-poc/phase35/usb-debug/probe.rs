// SPDX-License-Identifier: MIT
mod http;
mod receiver;
#[allow(dead_code)]
mod wire;

#[derive(Debug, Copy, Clone, PartialEq)]
enum Reason {
    Lost,
    Replaced,
    Idle,
    ErrorAtFin,
}

#[derive(Clone, Copy)]
struct Trace {
    active: bool,
    count: u32,
    last: Option<u32>,
    reply: Option<u32>,
    done: Option<u32>,
    end: Option<(Reason, u32)>,
    error_at_fin: bool,
}
impl Trace {
    const EMPTY: Self = Self {
        active: false,
        count: 0,
        last: None,
        reply: None,
        done: None,
        end: None,
        error_at_fin: false,
    };
    fn start(&mut self) {
        *self = Self {
            active: true,
            ..Self::EMPTY
        };
    }
    fn feed(&mut self, ms: u32, n: usize) {
        self.count += n as u32;
        self.last = Some(ms);
    }
    fn reply(&mut self, ms: u32) {
        if self.active {
            self.reply = Some(ms);
        }
    }
    fn fault(&mut self) {
        self.error_at_fin = true;
    }
    fn done(&mut self, ms: u32) {
        if self.active {
            self.done = Some(ms);
            if self.error_at_fin {
                self.end(ms, Reason::ErrorAtFin);
            }
        }
    }
    fn end(&mut self, ms: u32, reason: Reason) {
        if self.active {
            self.end = Some((reason, ms));
            self.active = false;
        }
    }
}

#[derive(Default)]
struct Gate {
    sent: Option<u32>,
    next: usize,
}
impl Gate {
    fn sample(
        &mut self,
        traces: &[Trace; tcp::CONNS],
        ms: u32,
        ready: bool,
    ) -> Option<(usize, Trace)> {
        if self.sent.is_some_and(|t| ms.wrapping_sub(t) < 250) {
            return None;
        }
        for j in 0..traces.len() {
            let i = (self.next + j) % traces.len();
            let trace = traces[i];
            if trace.active || trace.end.is_some() {
                self.next = (i + 1) % traces.len();
                self.sent = Some(ms);
                return ready.then_some((i, trace));
            }
        }
        None
    }
}

// Offline harness. Formatting and stdout run outside the poll path.
fn stamp(t: Option<u32>) -> String {
    t.map_or_else(|| "-".into(), |v| v.to_string())
}
fn main() {
    let mut gate = Gate::default();
    let mut traces = [Trace::EMPTY; tcp::CONNS];
    traces[0].start();
    traces[1].start();
    assert!(gate.sample(&traces, u32::MAX - 99, false).is_none());
    assert!(gate.sample(&traces, 149, true).is_none());
    assert_eq!(gate.sample(&traces, 150, true).unwrap().0, 1);

    for (size, actual, reason) in [
        (1048575, 1048575, Reason::Lost),
        (1048576, 1048576, Reason::Lost),
        (1048576, 1048575, Reason::Idle),
        (4096, 1, Reason::Replaced),
        (4096, 1, Reason::ErrorAtFin),
    ] {
        let mut s = http::Server::new();
        let mut t = tcp::Tcp::default();
        t.0[0].id = 1;
        t.0[0].fin = reason == Reason::ErrorAtFin;
        t.0[0].rx.extend(
            format!("POST /probe HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: {size}\r\n\r\n")
                .bytes(),
        );
        t.0[0].rx.extend(std::iter::repeat_n(0xab, actual));
        let mut ms = gate.sent.unwrap() + 250;
        let poll = |s: &mut http::Server, t: &mut tcp::Tcp, ms| {
            http::poll(t, &mut (), s, &mut [0; 3072], b"TEST_123", ms);
            assert_eq!(s.progress.unwrap().received, s.trace[0].count as usize);
        };
        while t.avail(0) > 0 {
            ms += 1;
            assert!(ms < gate.sent.unwrap() + 650);
            poll(&mut s, &mut t, ms);
        }
        assert_eq!(s.trace[0].last, Some(ms));
        assert_eq!(s.trace[0].done, None);
        if size == actual || t.0[0].fin {
            assert_eq!(s.trace[0].reply, Some(ms));
            t.1 = 1024;
            poll(&mut s, &mut t, ms + 1);
            assert_eq!(s.trace[0].done, Some(ms + 1));
        } else {
            assert!(s.trace[0].reply.is_none());
        }
        match reason {
            Reason::Lost => t.0[0].id = 0,
            Reason::Replaced => t.0[0].id = 2,
            _ => (),
        }
        ms += 10000;
        poll(&mut s, &mut t, ms);
        let (slot, x) = gate.sample(&s.trace, ms, true).unwrap();
        assert_eq!(x.count, actual as u32);
        let (why, end) = x.end.unwrap();
        assert_eq!(why, reason);
        let shown = http::Display::default().sample(&s, ms).unwrap();
        assert_eq!(shown.total, size);
        assert_eq!(
            shown.state,
            match reason {
                Reason::Lost => http::State::Done,
                Reason::Idle => http::State::Timeout,
                Reason::Replaced => http::State::Disconnected,
                Reason::ErrorAtFin => http::State::Short,
            }
        );
        println!(
            "U1 {ms} {slot} {} {} {} {} {why:?} {end}",
            x.count,
            stamp(x.last),
            stamp(x.reply),
            stamp(x.done)
        );
    }
}
