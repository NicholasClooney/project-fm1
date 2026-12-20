// SPDX-License-Identifier: MPL-2.0
//! Main-loop-side SysEx bridge for fm1-base BLE-MIDI USB event words.
//! Instantiate one per connection, reset on disconnect or queue overrun.
#![no_std]

#[derive(Default)]
pub struct Receiver { used: usize, active: bool }
impl Receiver {
    pub fn reset(&mut self) { *self = Self::default(); }
    /// Keep the same buffer until complete. A returned length identifies
    /// the payload without F0/F7. The caller must verify sequence and CRC.
    pub fn push(&mut self, word:u32, dst:&mut [u8;269]) -> Option<usize> {
        let cin = word & 15;
        if cin == 15 && (word >> 8) as u8 >= 0xf8 { return None; }
        if !(4..=7).contains(&cin) { self.reset(); return None; }
        let n = if cin==4 { 3 } else { cin-4 };
        for i in 0..n {
            let b = (word >> (8*(i+1))) as u8;
            if b==0xf0 && i==0 {
                self.active = true; self.used=0;
            } else if self.active && b==0xf7 && cin!=4 && i+1==n {
                let len=self.used;
                self.reset();
                return matches!(len,5|269).then_some(len);
            } else if self.active && b<128 && self.used<dst.len() {
                dst[self.used]=b; self.used+=1;
            } else { self.reset(); return None; }
        }
        if cin!=4 { self.reset(); }
        None
    }
}
/// Event words for the transmit ring, e.g. a 5-byte reply uses 3 words.
pub fn encode(p:&[u8], mut emit:impl FnMut(u32)) -> bool {
    if !matches!(p.len(),5|269) || p.iter().any(|b| *b>=128) { return false; }
    let mut word=0; let mut n=0;
    for b in core::iter::once(0xf0).chain(p.iter().copied()).chain(core::iter::once(0xf7)) {
        n+=1; word |= (b as u32) << (8*n);
        if b==0xf7 { emit(word | (4+n)); }
        else if n==3 { emit(word|4); n=0; word=0; }
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    unsafe extern "C" {
        fn codec(words:*const u32, count:u32, cap:u16, out:*mut u32) -> u32;
    }
    #[test] fn codec_round_trip() {
        for len in [5,269] {
            let mut src=[0;269];
            src[..3].copy_from_slice(&[125,70,77]);
            for i in 3..len {src[i]=(i&127) as u8;}
            let mut words=[0;91]; let mut count=0;
            assert!(encode(&src[..len],|w|{words[count]=w;count+=1}));
            if len==5 {assert_eq!(reply(src[..5].try_into().unwrap()).unwrap(),words[..3]);}
            for cap in 20..=244 {
                let mut got=[0;91];
                assert_eq!(unsafe{codec(words.as_ptr(),count as u32,cap,got.as_mut_ptr())} as usize,count);
                let mut rx=Receiver::default(); let mut buf=[0;269];
                for &w in &got[..count-1] {
                    assert_eq!(rx.push(w,&mut buf),None);
                    assert_eq!(rx.push(0xf80f,&mut buf),None);
                }
                assert_eq!(rx.push(got[count-1],&mut buf),Some(len));
                assert_eq!(buf,src);
            }
        }
    }
    #[test] fn malformed_and_overflow() {
        let mut rx=Receiver::default(); let mut buf=[0;269];
        assert!(!encode(&[128;5],|_|panic!()));
        assert_eq!(rx.push(0xf705,&mut buf),None);
        rx.push(0xf004,&mut buf);
        for _ in 0..100 {assert_eq!(rx.push(4,&mut buf),None);}
        assert_eq!(rx.push(0xf705,&mut buf),None);
        rx.push(0xf004,&mut buf); rx.reset();
        assert_eq!(rx.push(4,&mut buf),None);
        assert_eq!(rx.push(0xf705,&mut buf),None);
    }
}

/// Encode a protocol reply for one atomic enqueue of all three events.
pub fn reply(p:&[u8;5]) -> Option<[u32;3]> {
    if p.iter().any(|b| *b>=128) { return None; }
    Some([u32::from_le_bytes([4,0xf0,p[0],p[1]]),
          u32::from_le_bytes([4,p[2],p[3],p[4]]),
          u32::from_le_bytes([5,0xf7,0,0])])
}
