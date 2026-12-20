// SPDX-License-Identifier: MIT
// Only dirty the 40 rows below the QR quiet zone.
pub fn upload(c: &mut Canvas, ip: u32, p: Option<crate::http::Progress>, offline: bool, lost: bool) {
    use crate::http::State::*;
    let mut top = Line::<40>::new();
    let mut bottom = Line::<40>::new();
    // `offline`: the radio is off. `lost`: the access point sent the device away, not the user.
    if lost {
        bottom.put(b"WiFi lost ");
    } else if offline {
        bottom.put(b"Radio off ");
    }
    if let Some(p) = p {
        top.number(p.received as i32)
            .put(b"/")
            .number(p.total as i32)
            .put(b" B");
        bottom.put(match p.state {
            Receiving if offline => b"Aborted",
            Receiving => b"RX idle ",
            Reply if offline => b"Reply lost",
            Reply => b"Reply queueing",
            Queued => b"Reply queued",
            Excess => b"Excess data",
            Short => b"Early FIN",
            Timeout => b"RX timeout",
            Disconnected => b"TCP lost",
            ReplyLost => b"Reply lost",
            ReplyTimeout => b"TX timeout",
            Error => b"RX error",
        });
        if p.state == Receiving && !offline {
            bottom.number(p.idle as i32).put(b"s");
        }
        if matches!(p.state, Reply | Queued | ReplyLost | ReplyTimeout) {
            bottom.put(b" CRC ");
            for i in (0..8).rev() {
                bottom.put(&[b"0123456789ABCDEF"[((p.crc >> (4 * i)) & 15) as usize]]);
            }
        }
    }
    let mut addr = Line::<16>::new();
    addr.ip(ip);
    c.fill(0, BAR_Y, N, 40, INK);
    c.text(6, BAR_Y + 4, Face::Small, top.text(), WHITE, 8);
    c.text(
        N - 6 - text_w(Face::Small, addr.text(), 8),
        BAR_Y + 4,
        Face::Small,
        addr.text(),
        WHITE,
        8,
    );
    c.text(6, BAR_Y + 21, Face::Small, bottom.text(), WHITE, 8);
    let rec = b"REC exit";
    c.text(
        N - 6 - text_w(Face::Small, rec, 8),
        BAR_Y + 21,
        Face::Small,
        rec,
        GREEN,
        8,
    );
    c.mark(0, BAR_Y, N, 40);
}

/// The session's last counters, below the bar, over the QR that is no longer useful.
pub fn summary(c: &mut Canvas, s: &crate::http::Summary) {
    c.fill(0, 0, N, BAR_Y, INK);
    for (i, row) in s.rows().iter().enumerate() {
        c.text(6, 4 + 16 * i as i32, Face::Small, row.text(), WHITE, 8);
    }
    c.mark(0, 0, N, BAR_Y);
}
