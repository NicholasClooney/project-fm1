// SPDX-License-Identifier: MIT
// One authenticated body at a time. No body storage.
pub const LIMIT: usize = 2048;
pub const MAX_SIZE: usize = 1_048_576;

pub struct Receiver {
    expected: usize, // zero while idle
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
            expected: 0,
            count: 0,
            crc: 0,
        }
    }

    pub fn checksum(&self) -> u32 {
        !self.crc
    }

    pub fn abort(&mut self) {
        *self = Self::new();
    }

    // Keep dispatch and receipt identifiable in the linked ELF.
    #[inline(never)]
    pub fn start(&mut self, headers: &[u8], key: &[u8; 8]) -> Result<usize, u16> {
        if self.expected != 0 {
            return Err(409);
        }
        let (auth, length) = parse(headers, b"POST /probe HTTP/1.1\r")?;
        if key == b"00000000" || auth != Some(key.as_slice()) {
            return Err(403);
        }
        self.expected = match length.map(|n| n as usize) {
            Some(n @ 1..=MAX_SIZE) => n,
            Some(0) | None => return Err(400),
            _ => return Err(413),
        };
        self.count = 0;
        self.crc = !0;
        Ok(self.expected)
    }

    pub fn feed(&mut self, bytes: &[u8]) -> Result<(), u16> {
        if self.expected == 0 || bytes.len() > self.expected - self.count {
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
        if receipt.expected == 0 || receipt.count != receipt.expected {
            return Err(400);
        }
        let prefix = br#"{"bytes":"#;
        let mut suffix = *br#","crc32":"00000000"}"#;
        let mut crc = receipt.checksum();
        for digit in suffix.iter_mut().rev().skip(2).take(8) {
            *digit = b"0123456789abcdef"[(crc & 15) as usize];
            crc >>= 4;
        }

        let mut count = receipt.count;
        let mut digits = [0; 7]; // MAX_SIZE has seven decimal digits.
        let mut first = digits.len();
        while count > 0 {
            first -= 1;
            digits[first] = b'0' + (count % 10) as u8;
            count /= 10;
        }
        let mut end = 0;
        for part in [prefix.as_slice(), &digits[first..], &suffix] {
            out.get_mut(end..end + part.len())
                .ok_or(400u16)?
                .copy_from_slice(part);
            end += part.len();
        }
        Ok(end)
    }
}
