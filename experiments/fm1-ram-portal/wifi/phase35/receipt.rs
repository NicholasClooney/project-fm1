// SPDX-License-Identifier: MIT
use super::{http, Tcp, Wire, KEY};

// Independent zlib.crc32 vectors for the seven browser presets.
const CASES: [(usize, u32); 7] = [
    (4096, 0xa2912082),
    (204800, 0xfa8191cc),
    (262144, 0xc790bff6),
    (524288, 0xd743a794),
    (786432, 0xcbd1187d),
    (1048575, 0x04a8505f),
    (1048576, 0x04d0e435),
];

fn upload(n: usize, crc: u32, capacity: Option<usize>) -> (Tcp, Wire, u32) {
    let mut t = Tcp::new();
    t.ip = 2;
    t.listen(80, 1460, 1460);
    let mut w = Wire::new();
    let mut server = http::Server::new();
    w.input(&mut t, 0, 2, &[]);
    let mut seq = 1;
    let head = format!("POST /probe HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: {n}\r\n\r\n");
    let mut data = head.into_bytes();
    data.extend((0..n).map(|i| i as u8));
    for chunk in data.chunks(1400) {
        w.input(&mut t, seq, 16, chunk);
        seq += chunk.len() as u32;
        if let Some(space) = capacity.filter(|_| seq as usize == data.len() + 1) {
            // Occupy the real TX ring just before the response. ACK only this
            // synthetic prefix so the short HTTP write remains outstanding.
            let prefix = vec![0; super::tcp::TXB - space];
            assert_eq!(t.write(0, &prefix), prefix.len());
            t.poll(&mut w, 0);
            assert_eq!(w.body, prefix);
            w.body.clear();
            w.sequences.clear();
            http::poll(&mut t, &mut w, &mut server, &mut [0; 3072], KEY, 0);
            assert_eq!(server.progress.unwrap().state, http::State::Reply);
            assert_eq!(t.space(0), 0);
            t.poll(&mut w, 0);
            assert_eq!(w.body.len(), space);
            assert!(w.fins.is_empty());
            w.ack = w.ack.wrapping_add(prefix.len() as u32);
            w.input(&mut t, seq, 16, &[]);
        }
        http::poll(&mut t, &mut w, &mut server, &mut [0; 3072], KEY, 0);
        t.poll(&mut w, 0);
    }
    let p = server.progress.unwrap();
    assert_eq!((p.received, p.crc, p.state), (n, crc, http::State::Queued));
    if let Some(space) = capacity {
        assert_eq!(w.sequences, [w.ack, w.ack.wrapping_add(space as u32)]);
    } else {
        assert_eq!(w.sequences, [w.ack]);
    }
    assert_eq!(w.fins, [w.ack.wrapping_add(w.body.len() as u32)]);
    let (headers, body) = std::str::from_utf8(&w.body)
        .unwrap()
        .split_once("\r\n\r\n")
        .unwrap();
    assert!(headers.starts_with("HTTP/1.1 200 "));
    assert_eq!(body, format!(r#"{{"bytes":{n},"crc32":"{crc:08x}"}}"#));
    // The same receipt rides in the headers, once each, so a client that stalls on the body can still confirm.
    let header = |name: &str| -> Vec<&str> {
        headers.lines().filter_map(|l| l.strip_prefix(name)).collect()
    };
    assert_eq!(header("X-FM1-Bytes: "), [n.to_string()]);
    assert_eq!(header("X-FM1-CRC32: "), [format!("{crc:08x}")]);
    assert_eq!(header("Content-Length: "), [body.len().to_string()]);
    assert_eq!(headers.lines().count(), 7);
    (t, w, seq)
}

// Simulate the client's HTTP framing independently of its JSON validator.
fn complete(bytes: &[u8], eof: bool) -> bool {
    let Some((head, body)) = std::str::from_utf8(bytes).unwrap().split_once("\r\n\r\n") else {
        return false;
    };
    for line in head.lines() {
        if let Some((key, value)) = line.split_once(':') {
            if key.eq_ignore_ascii_case("Content-Length") {
                return body.len() == value.trim().parse::<usize>().unwrap();
            }
        }
    }
    eof
}

#[test]
fn delayed_or_lost_fin() {
    for (n, crc) in CASES {
        let (mut t, mut w, seq) = upload(n, crc, None);
        // M65 framed the same JSON by EOF. Replay that framing as a control.
        let text = std::str::from_utf8(&w.body).unwrap();
        let (headers, body) = text.split_once("\r\n\r\n").unwrap();
        let old_headers = headers
            .lines()
            .filter(|line| !line.to_ascii_lowercase().starts_with("content-length:"))
            .collect::<Vec<_>>()
            .join("\r\n");
        let old = format!("{old_headers}\r\n\r\n{body}");
        assert!(!complete(old.as_bytes(), false));
        assert!(complete(old.as_bytes(), true));
        assert!(complete(&w.body, false));
        assert!(complete(&w.body, true));
        w.ack = w.fins[0];
        w.input(&mut t, seq, 16, &[]);
        t.poll(&mut w, 249);
        assert_eq!(w.fins.len(), 1);
        t.poll(&mut w, 250);
        assert_eq!(w.fins, [w.ack, w.ack]);
        assert_eq!(w.sequences.len(), 1);
        assert!(complete(&w.body, false));
    }
}

#[test]
fn short_write_then_lost_body_tail() {
    let (n, crc) = CASES[6];
    let (_, baseline, _) = upload(n, crc, None);
    for space in [3, baseline.body.len() - 1] {
        let (mut t, mut w, seq) = upload(n, crc, Some(space));
        assert_eq!(w.body, baseline.body);
        // Drop segment two. Its following FIN cannot bridge the sequence gap.
        let delivered = &baseline.body[..space];
        assert!(!complete(delivered, false));
        assert!(!complete(delivered, true));
        w.ack = w.sequences[1];
        w.input(&mut t, seq, 16, &[]);
        w.body.clear();
        w.sequences.clear();
        t.poll(&mut w, 250);
        assert_eq!(w.sequences, [w.ack]);
        assert_eq!(w.body, &baseline.body[space..]);
        assert_eq!(t.st.retransmits, 1);
        assert!(complete(&[delivered, &w.body].concat(), false));
    }
}

#[test]
fn lost_ack_replays_same_sequence_until_acknowledged() {
    let (n, crc) = CASES[0];
    let (mut t, mut w, seq) = upload(n, crc, None);
    let original = std::mem::take(&mut w.body);
    let fin = w.fins[0];
    t.poll(&mut w, 250);
    assert_eq!(w.sequences, [w.ack, w.ack]);
    assert_eq!(w.body, original);
    assert_eq!(w.fins, [fin, fin]);
    assert_eq!(t.st.retransmits, 1);
    w.ack = fin.wrapping_add(1);
    w.input(&mut t, seq, 16, &[]);
    t.poll(&mut w, 1000);
    assert_eq!(t.st.bytes_out, original.len() as u32);
    assert_eq!(w.sequences.len(), 2);
    assert_eq!(w.fins.len(), 2);
}
