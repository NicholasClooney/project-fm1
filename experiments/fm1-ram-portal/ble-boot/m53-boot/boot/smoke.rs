// PC offsets from the audited M53 disassembly. Never enter reset or application.
use fm1_core::{Bus, Cpu};
use fm1_soc::{machine::cpu0_step, Soc, RAM_BASE as B};

fn run(raw: &[u8], key: usize, expected: u32, diagnostic: bool) {
    let mut s = Soc::new(0x80000, vec![]);
    let mut c = Cpu::new(B + 0x2000);
    c.regs[0] = B + 0x1000;
    if key != 0 {
        s.periph.keys_down[key] = true;
    }
    for (i, &v) in raw.iter().enumerate() {
        s.write8(c.pc + i as u32, v);
    }
    for i in 0x2f40..0x3060 {
        s.write8(B + i, 0xa5);
    }
    let mut boot = false;
    let mut scan = false;
    let mut play = false;
    let mut local = false;
    let mut status = Vec::new();
    let mut unknown = Vec::new();
    println!("key={key} diagnostic={diagnostic}");
    for n in 0..45_000_000 {
        let pc = c.pc;
        let a = pc.wrapping_sub(B);
        assert!(
            a % 2 == 0 && ((0x2000..0x2012).contains(&a) || (0x2070..0x2e76).contains(&a)),
            "unexpected PC {pc:#x}"
        );
        match a {
            0x24cc => {
                assert_eq!(c.regs[0], B + 0x1000);
                assert!((0x2f40..0x3060).all(|i| s.read8(B + i) == 0));
                boot = true;
            }
            0x2540 => assert_eq!(c.regs[0], 1),
            0x2546 => {
                assert_eq!(c.regs[0], expected);
                scan = true;
            }
            0x2e74 => play = true,
            0x26b2 => local = true,
            0x2732 | 0x2740 | 0x274e => status.push(c.regs[0]),
            0x2cec | 0x2ce6 => panic!("unexpected read_at or handoff at {pc:#x}"),
            0x25a4 => {
                assert!(boot && scan);
                assert_eq!((play, local), (expected == 2, expected == 0));
                assert_eq!(c.regs[0], 0x10000);
                assert!(b"usb_update_mode\0"
                    .iter()
                    .enumerate()
                    .all(|(i, v)| s.read8(B + 0x7fd80 + i as u32) == *v));
                if diagnostic {
                    assert_eq!(status, [20, 0, 0]);
                    assert_eq!(unknown, [0x40200, 0x13000, 0x40200]);
                } else {
                    assert_ne!(key, 0);
                }
                println!("{n} steps before reset, keys={expected} play={play} status={status:?}");
                return;
            }
            _ => {}
        }
        s.advance(16);
        assert!(!s.reset_due());
        cpu0_step(&mut c, &mut s).unwrap_or_else(|e| panic!("{pc:#x}: {e}"));
        assert!(
            !s.reset_due()
                && s.resets == 0
                && s.emu_cause == 0
                && s.dbg_cause == 0
                && c.unknown_const_count == 0,
            "fault at {pc:#x}"
        );
        for u in &s.unknown_accesses()[unknown.len()..] {
            println!("step {} PC {pc:#x} {u:#x?}", n + 1);
            assert!(boot && scan && local && !play && key == 0);
            assert!(u.is_write && u.width == 4 && u.value == 0);
            if unknown.is_empty() {
                assert_eq!((a, u.addr), (0x26ea, 0x40200));
            }
            if !diagnostic {
                return;
            }
            unknown.push(u.addr);
            assert!(unknown.len() <= 3);
        }
    }
    panic!("instruction limit at {:#x}", c.pc);
}

fn main() {
    let raw = include_bytes!("../../../scratch/m53/boot/raw");
    run(raw, 13, 1, false);
    run(raw, 12, 2, false);
    run(raw, 0, 0, false);
    run(raw, 0, 0, true);
}
