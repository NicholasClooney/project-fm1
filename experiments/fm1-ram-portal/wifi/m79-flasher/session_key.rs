// SPDX-License-Identifier: MIT
//! A session key made on the device at boot, for the QR fragment and the X-FM1 header.
//! Eight characters of the base64url alphabet from the chip's RNG (48 bits). It is shown on
//! the FM-1's screen only. Nothing about it is compiled into the app.
const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

/// Fills `out` from `rng` (32 bits a call). False when the source looks dead: the same word every
/// time, or the all-zero placeholder, after a few tries.
pub fn fill(mut rng: impl FnMut() -> u32, out: &mut [u8; 8]) -> bool {
    for _ in 0..4 {
        let (a, b) = (rng(), rng());
        if a == b {
            continue;
        }
        let bits = (a as u64) | (b as u64) << 32;
        for (i, c) in out.iter_mut().enumerate() {
            *c = ALPHABET[((bits >> (6 * i)) & 63) as usize];
        }
        if out != b"00000000" {
            return true;
        }
    }
    false
}
