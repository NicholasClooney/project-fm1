// SPDX-License-Identifier: MIT
pub struct Session {
    pub next: u16,
    peer: Option<(u32,u16)>,
    sum: u32,
}
pub fn update(mut crc:u32, data:&[u8])->u32 {
    for b in data {
        crc ^= *b as u32;
        for _ in 0..8 { crc=(crc>>1) ^ (0xedb88320 & 0u32.wrapping_sub(crc&1)); }
    }
    crc
}
impl Session {
    pub fn new()->Self { Self{next:0,peer:None,sum:!0} }
    pub fn feed(&mut self,peer:(u32,u16),p:&[u8])->Option<[u8;5]> {
        if p==[125,70,77,1,0] {return Some([125,70,77,1,1])}
        if p.len()!=269 || p[..3]!=[125,70,77] || p[3]>127 || p[4]>127 ||
           p[5..].iter().any(|&x| x>15) {return None}
        let crc=p[261..].iter().fold(0u32,|v,&x|(v<<4)|x as u32);
        if !update(!0,&p[..261])!=crc || self.peer.is_some_and(|x|x!=peer) {return None}
        let seq=p[3] as u16+128*p[4] as u16;
        if seq==self.next && seq<1600 {
            self.peer=Some(peer);
            for pair in p[5..261].chunks_exact(2) {
                self.sum=update(self.sum,&[16*pair[0]+pair[1]]);
            }
            self.next+=1;
        }
        Some([125,70,77,(self.next%128) as u8,(self.next/128) as u8])
    }
    pub fn crc(&self)->u32 { !self.sum }
}
