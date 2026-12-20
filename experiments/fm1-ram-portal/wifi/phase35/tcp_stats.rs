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

    /// The running counters in the shape the final screen reads.
    pub fn counters(&self) -> crate::http::Counters {
        let st = self.st;
        crate::http::Counters {
            seg_in: st.seg_in,
            seg_out: st.seg_out,
            retransmits: st.retransmits,
            timeouts: st.timeouts,
            fast: st.fast,
            dropped_order: st.dropped_order,
            held: st.held,
            bad_sum: st.bad_sum,
            resets_out: st.resets_out,
            evicted: st.evicted,
        }
    }
}
