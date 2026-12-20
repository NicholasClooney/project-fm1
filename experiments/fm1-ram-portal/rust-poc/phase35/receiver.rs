// SPDX-License-Identifier: MIT
// One authenticated body at a time. No body storage.
pub const LIMIT: usize = 2048;
pub const SIZE: usize = 4096;

pub struct Receiver {
    count: usize,
    crc: u32,
}

fn field(line: &[u8]) -> Result<(&[u8], &[u8]), u16> {
    let line = line.strip_suffix(b"\r").ok_or(400u16)?;
    let colon = line.iter().position(|&b| b == b':').ok_or(400u16)?;
    let name = &line[..colon];
    let value = &line[colon + 1..];
    if name.is_empty()
        || !name.iter().all(|b| b.is_ascii_alphanumeric() || *b == b'-')
        || !value
            .iter()
            .all(|b| b.is_ascii_graphic() || matches!(b, b' ' | b'\t'))
    {
        return Err(400);
    }
    Ok((name, value.trim_ascii()))
}

fn parse<'a>(headers: &'a [u8], request: &[u8]) -> Result<(Option<&'a [u8]>, Option<u32>), u16> {
    if headers.len() > LIMIT || !headers.ends_with(b"\r\n\r\n") {
        return Err(400);
    }
    let mut lines = headers[..headers.len() - 3].split(|&b| b == b'\n');
    if lines.next() != Some(request) {
        return Err(404);
    }
    let mut auth = None;
    let mut length = None;
    for (index, line) in lines.clone().enumerate() {
        let (name, value) = field(line)?;
        // Bound storage independently of the number of fields.
        if lines.clone().take(index).any(|prev| {
            prev.get(name.len()) == Some(&b':') && prev[..name.len()].eq_ignore_ascii_case(name)
        }) {
            return Err(400);
        }
        if name.eq_ignore_ascii_case(b"x-fm1") {
            auth = Some(value);
        } else if name.eq_ignore_ascii_case(b"transfer-encoding") {
            return Err(400);
        } else if name.eq_ignore_ascii_case(b"content-length") {
            if value.is_empty() || !value.iter().all(u8::is_ascii_digit) {
                return Err(400);
            }
            length = Some(
                value
                    .iter()
                    .try_fold(0u32, |n, d| {
                        n.checked_mul(10)?.checked_add((d - b'0') as u32)
                    })
                    .ok_or(400u16)?,
            );
        }
    }
    Ok((auth, length))
}

pub fn valid_get(head: &[u8]) -> bool {
    matches!(parse(head, b"GET / HTTP/1.1\r"), Ok((_, None | Some(0))))
}

impl Receiver {
    pub const fn new() -> Self {
        Self {
            count: usize::MAX,
            crc: 0,
        }
    }

    pub fn abort(&mut self) {
        *self = Self::new();
    }

    // Keep dispatch and receipt identifiable in the linked ELF.
    #[inline(never)]
    pub fn start(&mut self, headers: &[u8], key: &[u8; 8]) -> Result<(), u16> {
        if self.count != usize::MAX {
            return Err(409);
        }
        let (auth, length) = parse(headers, b"POST /probe HTTP/1.1\r")?;
        if key == b"00000000" || auth != Some(key.as_slice()) {
            return Err(403);
        }
        match length.map(|n| n as usize) {
            Some(SIZE) => (),
            Some(n) if n > SIZE => return Err(413),
            _ => return Err(400),
        }
        self.count = 0;
        self.crc = !0;
        Ok(())
    }

    pub fn feed(&mut self, bytes: &[u8]) -> Result<(), u16> {
        if self.count > SIZE || bytes.len() > SIZE - self.count {
            self.abort();
            return Err(400);
        }
        self.crc = crate::wire::update(self.crc, bytes);
        self.count += bytes.len();
        Ok(())
    }

    #[inline(never)]
    pub fn finish(&mut self, out: &mut [u8]) -> Result<usize, u16> {
        let receipt = core::mem::replace(self, Self::new());
        if receipt.count != SIZE {
            return Err(400);
        }
        let mut body = *br#"{"bytes":4096,"crc32":"00000000"}"#;
        let mut crc = !receipt.crc;
        for digit in body.iter_mut().rev().skip(2).take(8) {
            *digit = b"0123456789abcdef"[(crc & 15) as usize];
            crc >>= 4;
        }
        out.get_mut(..body.len())
            .ok_or(400u16)?
            .copy_from_slice(&body);
        Ok(body.len())
    }
}
