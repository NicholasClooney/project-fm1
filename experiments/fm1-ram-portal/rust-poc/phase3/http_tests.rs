// SPDX-License-Identifier: MIT
use super::*;

struct Fragmented {
    input: io::Cursor<Vec<u8>>,
    output: Vec<u8>,
    timeout: bool,
}
impl Read for Fragmented {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        let limit = buf.len().min(3);
        let n = self.input.read(&mut buf[..limit])?;
        if self.timeout && n == 0 {
            return Err(io::ErrorKind::TimedOut.into());
        }
        Ok(n)
    }
}
impl Write for Fragmented {
    fn write(&mut self, buf: &[u8]) -> io::Result<usize> {
        let n = buf.len().min(2);
        self.output.extend_from_slice(&buf[..n]);
        Ok(n)
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[test]
fn framing_and_disconnect() {
    let media = Mutex::new(sim::Flash::new());
    let mut stream = Fragmented {
        input: io::Cursor::new(vec![]),
        output: Vec::new(),
        timeout: false,
    };
    let request = "POST /check HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: 603156\r\n";
    for bad in [
        "x-fm1: TEST_123",
        "Content-Length: 603156",
        "Transfer-Encoding: chunked",
        " abc: 1",
        "\nX: a",
    ] {
        let mut s = SESSION.lock().unwrap();
        assert!(
            s.start(format!("{request}{bad}\r\n\r\n").as_bytes(), b"TEST_123")
                .is_err()
        );
    }
    for len in ["-1", "+1", "4294967296", "0", "9999999", ""] {
        let mut s = SESSION.lock().unwrap();
        assert!(
            s.start(
                format!("{}\r\n", request.replace("603156", len)).as_bytes(),
                b"TEST_123"
            )
            .is_err()
        );
    }
    let headers = format!("{request}\r\n").into_bytes();
    {
        let mut owner = SESSION.lock().unwrap();
        owner.start(&headers, b"TEST_123").unwrap();
        stream.input = io::Cursor::new(headers.clone());
        serve(&mut stream, &media).unwrap();
        assert!(stream.output.starts_with(b"HTTP/1.1 409"));
        assert_eq!(owner.remaining(), 603156);
        assert!(owner.feed(&vec![0; 603157]).is_err());
        assert_eq!(owner.remaining(), 0);
    }
    for timeout in [true, false] {
        stream.timeout = timeout;
        stream.input = io::Cursor::new(headers.clone());
        stream.output.clear();
        let result = serve(&mut stream, &media);
        if timeout {
            assert_eq!(result.unwrap_err().kind(), io::ErrorKind::TimedOut)
        } else {
            result.unwrap();
            assert!(stream.output.starts_with(b"HTTP/1.1 400"));
            assert!(stream.output.ends_with(b"\r\n\r\n"));
        }
        assert_eq!(SESSION.lock().unwrap().remaining(), 0);
    }

    replay_and_compare(&media);
}

fn replay_and_compare(media: &Mutex<sim::Flash>) {
    let generate = |case: &str| {
        let out = std::process::Command::new("python3")
            .args(["rust-poc/phase3/fixture.py", case])
            .output()
            .unwrap();
        assert!(out.status.success());
        out.stdout
    };
    let file = generate("");
    let oracle = generate("oracle");
    let send = |path: &str, body: &[u8], declared: usize| {
        let mut input = format!(
            "POST {path} HTTP/1.1\r\nX-FM1: TEST_123\r\nContent-Length: {declared}\r\n\r\n"
        )
        .into_bytes();
        input.extend_from_slice(body);
        let mut stream = Fragmented {
            input: io::Cursor::new(input),
            output: Vec::new(),
            timeout: false,
        };
        serve(&mut stream, media).unwrap();
        String::from_utf8(stream.output).unwrap()
    };
    assert!(send("/check", &generate("ota"), file.len()).starts_with("HTTP/1.1 400"));
    assert!(media.lock().unwrap().bytes.iter().all(|&b| b == 0xa5));
    for stop in [0, 71, 142, 143] {
        let reply = send("/check", &file, file.len());
        let id = reply
            .split_once("\"id\":")
            .unwrap()
            .1
            .split(',')
            .next()
            .unwrap();
        for (i, sector) in file[0x4414..].chunks_exact(4096).enumerate() {
            let path = format!("/sector/{id}/{i}");
            if i == stop {
                assert!(send(&path, &sector[..700], 4096).starts_with("HTTP/1.1 400"));
                let flash = media.lock().unwrap();
                let at = 0x4000 + i * 4096;
                assert_eq!(&flash.bytes[..at], &oracle[..at]);
                assert!(flash.bytes[at..].iter().all(|&b| b == 0xa5));
                break;
            }
            let ack = send(&path, sector, 4096);
            assert!(ack.ends_with(if i == 142 {
                r#"{"done":true}"#
            } else {
                r#"{"done":false}"#
            }));
        }
    }
    assert_eq!(&*media.lock().unwrap().bytes, oracle.as_slice());
}
