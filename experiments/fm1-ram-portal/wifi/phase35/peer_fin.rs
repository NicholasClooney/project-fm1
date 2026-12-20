// SPDX-License-Identifier: MIT
// Included inside the staged tcp module so the original EOF contract stays intact.
impl Tcp {
    /// FIN arrived, possibly with unread bytes still in the receive ring.
    pub fn peer_fin(&self, i: usize) -> bool {
        self.c[i].state == State::CloseWait
    }
}
