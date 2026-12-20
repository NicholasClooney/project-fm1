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
    last_byte: u32,
}

impl Progress {
    fn start(slot: usize, total: usize, ms: u32) -> Self {
        Self {
            slot,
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
}

impl Display {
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
