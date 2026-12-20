// Build-only reachability probe. No device I/O or storage.
use crate::{install::Media, upload::Session};
use core::hint::black_box;

struct Inert;

impl Media for Inert {
    #[inline(never)]
    #[unsafe(export_name = "probe_erase")]
    fn erase(&mut self, at: u32) -> bool {
        black_box(at);
        black_box(false)
    }

    #[inline(never)]
    #[unsafe(export_name = "probe_program")]
    fn program(&mut self, at: u32, data: &[u8]) -> bool {
        black_box((at, data));
        black_box(false)
    }

    #[inline(never)]
    #[unsafe(export_name = "probe_read")]
    fn read(&mut self, at: u32, out: &mut [u8]) -> bool {
        black_box((at, out));
        black_box(false)
    }
}

// Drive separate calls from opaque input, without adding a second TCP adapter.
#[inline(never)]
#[unsafe(no_mangle)]
pub fn probe_upload(session: &mut Session, buf: &mut [u8], n: usize, key: &[u8; 8]) {
    match black_box(buf[0]) {
        0 => {
            let _ = black_box(session.start(&buf[..n], key));
        }
        1 => {
            let _ = black_box(session.feed(&buf[..n]));
        }
        2 => {
            let used = session.finish(&mut Inert, &mut buf[..512]);
            black_box(&buf[..used]);
        }
        3 => session.abort(),
        _ => {
            black_box(&include_bytes!("install.html")[..]);
        }
    }
}
