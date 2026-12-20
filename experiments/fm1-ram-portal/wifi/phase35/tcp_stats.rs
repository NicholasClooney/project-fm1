// SPDX-License-Identifier: MIT
// Included inside the staged tcp module: a read-only view of the private reply-direction state.
impl Tcp {
    /// (iss, snd_una, snd_max, tx_len, fin_queued, fin_seq) of connection `num` on slot `i`, even after it is
    /// freed, while the slot has not been reused. `http::tx_view` turns it into counters.
    pub fn tx_raw(&self, i: usize, num: u32) -> Option<(u32, u32, u32, u32, bool, u32)> {
        let c = &self.c[i];
        if c.num != num {
            return None;
        }
        Some((c.iss, c.snd_una, c.snd_max, c.tx_len, c.fin_queued, c.fin_seq))
    }
}
