// SPDX-License-Identifier: MIT
mod receiver;
#[allow(dead_code)]
#[path = "../phase2/wire.rs"]
mod wire;
use receiver::Receiver;

const KEY: &[u8; 8] = b"TEST_123";
const HEAD: &str = "POST /probe HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: 4096\r\n\r\n";

#[test]
fn framing() {
    let mut r = Receiver::new();
    for name in ["", "-4096", "+4096", "4294971392", "4 096", "4096,4096"] {
        assert!(r.start(HEAD.replace("4096", name).as_bytes(), KEY).is_err());
    }
    for extra in [
        "Transfer-Encoding: chunked",
        "tRansFer-Encoding:",
        "content-Length:4096",
        "X-Fm1: TEST_123",
        "Host: a\r\nHOST:b",
        " :x",
        ":x",
        "Bad :a",
        "Invalid",
        "Fold: a\r\n b",
        "Bad:\x00",
        "Bad:\rX",
        "Bad:\nX",
    ] {
        assert!(
            r.start(
                HEAD.replace("\r\n\r\n", &format!("\r\n{extra}\r\n\r\n"))
                    .as_bytes(),
                KEY
            )
            .is_err(),
            "{extra}"
        );
    }
    for bad in [
        HEAD.replace("Content-Length: 4096\r\n", ""),
        HEAD.replace("\r", ""),
        HEAD.trim_end().to_owned(),
        format!("{HEAD}0"),
    ] {
        assert!(r.start(bad.as_bytes(), KEY).is_err());
    }
    for n in [2049, 2048] {
        let h = HEAD.replace(
            "\r\n\r\n",
            &format!("\r\nA:{}\r\n\r\n", "a".repeat(n - HEAD.len() - 4)),
        );
        assert_eq!(r.start(h.as_bytes(), KEY).is_ok(), n == 2048);
    }
}

#[test]
fn current_key_and_only_probe() {
    let mut r = Receiver::new();
    for path in [
        "/", "/probe?x", "/probe/", "/check", "/sector", "/apply", "/backup", "/read",
    ] {
        assert_eq!(
            r.start(HEAD.replace("/probe", path).as_bytes(), KEY),
            Err(404)
        );
    }
    assert!(r
        .start(HEAD.replace("POST", "GET").as_bytes(), KEY)
        .is_err());
    for bad in [
        HEAD.replace("X-FM1: TEST_123\r\n", ""),
        HEAD.replace("TEST_123", "test_123"),
        HEAD.replace("123", "1234"),
    ] {
        assert_eq!(r.start(bad.as_bytes(), KEY), Err(403));
    }
    assert_eq!(r.start(HEAD.as_bytes(), b"NEXT_123"), Err(403));
    assert_eq!(
        r.start(HEAD.replace("TEST_123", "00000000").as_bytes(), b"00000000"),
        Err(403)
    );
    assert!(r.feed(&[0; 4096]).is_err());
}

#[test]
fn consumed_crc_and_restart() {
    let mut r = Receiver::new();
    let mut out = [0; 64];
    for n in [0, 1, 2048, 4095] {
        r.start(HEAD.as_bytes(), KEY).unwrap();
        r.feed(&vec![7; n]).unwrap();
        assert!(r.finish(&mut out).is_err());
        r.start(HEAD.as_bytes(), KEY).unwrap();
        r.feed(&vec![7; n]).unwrap();
        r.abort();
        assert!(r.feed(&[1]).is_err());
    }
    r.start(HEAD.as_bytes(), KEY).unwrap();
    r.feed(&[0; 4096]).unwrap();
    assert!(r.feed(&[0]).is_err());
    assert!(r.finish(&mut out).is_err());
    for (data, expected) in [
        ((0..4096).map(|i| i as u8).collect::<Vec<_>>(), "a2912082"),
        (vec![0; 4096], "c71c0011"),
    ] {
        for chunk in [1, 255, 1024, 3072, 4095, 4096] {
            r.start(HEAD.as_bytes(), KEY).unwrap();
            for part in data.chunks(chunk) {
                r.feed(part).unwrap();
                assert_eq!(r.start(HEAD.as_bytes(), KEY), Err(409));
            }
            let n = r.finish(&mut out).unwrap();
            assert_eq!(
                &out[..n],
                format!(r#"{{"bytes":4096,"crc32":"{expected}"}}"#).as_bytes()
            );
            assert!(r.finish(&mut out).is_err());
        }
    }
}

#[test]
fn get_uses_same_framing() {
    for extra in ["", "Content-Length: 0\r\n"] {
        assert!(receiver::valid_get(
            format!("GET / HTTP/1.1\r\n{extra}\r\n").as_bytes()
        ));
    }
    for extra in [
        "Content-Length: 1",
        "Transfer-Encoding: identity",
        "Host:a\r\nhOST:b",
        "Invalid",
        "Content-Length: 4294967296",
    ] {
        assert!(!receiver::valid_get(
            format!("GET / HTTP/1.1\r\n{extra}\r\n\r\n").as_bytes()
        ));
    }
    assert!(!receiver::valid_get(HEAD.as_bytes()));
}

#[test]
fn lengths_and_zlib_vectors() {
    let mut r = Receiver::new();
    let mut out = [0; 64];
    let head = |n: usize| HEAD.replace("4096", &n.to_string());
    assert_eq!(r.start(head(0).as_bytes(), KEY), Err(400));
    assert_eq!(r.start(head(1048577).as_bytes(), KEY), Err(413));
    let data: Vec<u8> = (0..1048576).map(|i| i as u8).collect();
    for (n, crc) in [
        (1, "d202ef8d"),
        (4096, "a2912082"),
        (204800, "fa8191cc"),
        (1048575, "04a8505f"),
        (1048576, "04d0e435"),
    ] {
        let header = head(n);
        for stop in [0, n / 2, n - 1] {
            assert_eq!(r.start(header.as_bytes(), KEY), Ok(n));
            for part in data[..stop].chunks(3072) {
                r.feed(part).unwrap();
            }
            r.abort();
            assert!(r.finish(&mut out).is_err());
        }
        assert_eq!(r.start(header.as_bytes(), KEY), Ok(n));
        for part in data[..n].chunks(3071) {
            r.feed(part).unwrap();
        }
        let bytes = r.finish(&mut out).unwrap();
        assert_eq!(
            &out[..bytes],
            format!(r#"{{"bytes":{n},"crc32":"{crc}"}}"#).as_bytes()
        );
    }
}
