// SPDX-License-Identifier: MIT
//! Host-only UDP test for the FM-1 RAM receiver. Never sends a user file.
use std::{env, io, net::{Ipv4Addr, UdpSocket}, time::{Duration, Instant}};

const COUNT: usize = 1600;
const WAIT: Duration = Duration::from_millis(400);

fn crc32(data: &[u8]) -> u32 {
    let mut c = !0u32;
    for &b in data {
        c ^= b as u32;
        for _ in 0..8 {
            c = (c >> 1) ^ (0xedb88320 & 0u32.wrapping_sub(c & 1));
        }
    }
    !c
}

fn ack(next: usize) -> [u8; 5] {
    [125, b'F', b'M', (next % 128) as u8, (next / 128) as u8]
}

fn packet(seq: usize, data: &[u8]) -> [u8; 269] {
    let mut out = [0; 269];
    out[..5].copy_from_slice(&ack(seq));
    for (pair, b) in out[5..261].chunks_exact_mut(2).zip(&data[128 * seq..]) {
        pair.copy_from_slice(&[b >> 4, b & 15]);
    }
    let sum = crc32(&out[..261]);
    for (i, b) in out[261..].iter_mut().enumerate() {
        *b = ((sum >> (28 - 4 * i)) & 15) as u8;
    }
    out
}

fn receive(s: &UdpSocket, buf: &mut [u8]) -> io::Result<Option<usize>> {
    match s.recv(buf) {
        Ok(n) => Ok(Some(n)),
        Err(e) if matches!(e.kind(), io::ErrorKind::TimedOut | io::ErrorKind::WouldBlock) => Ok(None),
        Err(e) => Err(e),
    }
}

fn exchange(s: &UdpSocket, frame: &[u8], expected: usize) -> io::Result<()> {
    let mut buf = [0; 512];
    for _ in 0..6 {
        s.send(frame)?;
        let deadline = Instant::now() + WAIT;
        while let Some(left) = deadline.checked_duration_since(Instant::now()) {
            if left.is_zero() { break; }
            s.set_read_timeout(Some(left))?;
            let Some(n) = receive(s, &mut buf)? else { break };
            if buf[..n] == ack(expected) { return Ok(()); }
        }
    }
    Err(io::Error::new(io::ErrorKind::TimedOut, format!("missing ACK {expected}")))
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args().skip(1);
    let target = args.next().unwrap_or_else(|| "127.0.0.1".to_owned());
    if target == "--help" || target == "-h" {
        println!("Usage: probe [IPv4]  (default 127.0.0.1, UDP 37111)");
        return Ok(());
    }
    if args.next().is_some() { return Err("expected one IPv4 address".into()); }
    let ip: Ipv4Addr = target.parse()?;
    if ip.is_multicast() || ip.is_broadcast() || ip.is_unspecified() {
        return Err("expected a unicast IPv4 address".into());
    }
    let s = UdpSocket::bind((Ipv4Addr::UNSPECIFIED, 0))?;
    s.connect((ip, 37111))?;
    let data: Vec<u8> = (0..COUNT * 128).map(|i| (17 * i + i / 128) as u8).collect();
    exchange(&s, &ack(1), 129)?;
    exchange(&s, &packet(1, &data), 0)?;
    let mut bad = packet(0, &data);
    bad[5] ^= 1;
    s.set_read_timeout(Some(WAIT))?;
    s.send(&bad)?;
    if receive(&s, &mut [0; 512])?.is_some() {
        return Err("unexpected reply during CRC rejection test".into());
    }
    println!("ping OK, future sequence ACK 0, damaged frame got no reply");
    for seq in 0..COUNT {
        let p = packet(seq, &data);
        exchange(&s, &p, seq + 1)?;
        if seq == 0 { exchange(&s, &p, 1)?; }
    }
    println!("{} blocks acknowledged, duplicate ACK 1, sender {:08X}", COUNT, crc32(&data));
    Ok(())
}

#[test]
fn reference_crc() {
    assert_eq!(crc32(b"123456789"), 0xcbf43926);
    assert_eq!(ack(1600), [125, 70, 77, 64, 12]);
}
