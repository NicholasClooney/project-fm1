// SPDX-License-Identifier: MIT
#![no_std]
#![cfg_attr(target_arch = "pi32v2", feature(asm_experimental_arch))]
#![cfg_attr(target_arch = "pi32v2", feature(optimize_attribute))]

mod wire;
mod qr;
static mut CONFIG:[u8;113]={
    let mut bytes=[0u8;113];
    let tag=b"FM1-RAM-WIFI-V01";
    let mut i=0;
    while i<16 {bytes[i]=tag[i];i+=1;}
    bytes
};
fn load_config(name:&mut [u8;33],key:&mut [u8;64]){
    let ptr=core::ptr::addr_of_mut!(CONFIG).cast::<u8>();
    // Single startup reader, consume and clear RAM slot.
    for (i,out) in name.iter_mut().chain(key.iter_mut()).enumerate(){
        unsafe{let p=ptr.add(16+i);*out=p.read_volatile();p.write_volatile(0);}
    }
}
mod tcp;
mod http;
mod raw;
static mut ACCESS:[u8;24]=*b"FM1-LINK-SESSION00000000";
fn access()->[u8;8]{
 let mut a=[0;8];
 for (i,x) in a.iter_mut().enumerate(){
  *x=unsafe{core::ptr::addr_of!(ACCESS).cast::<u8>().add(16+i).read_volatile()};
 }
 a
}
static TCP: Global<tcp::Tcp> = Global::new(tcp::Tcp::new());
static BUF: Global<[u8;3072]> = Global::new([0;3072]);
impl tcp::Wire for net::Segments<'_> {
 fn segment(&mut self,_dst:u32)->Option<&mut [u8]>{Some(self.room(1480))}
 fn send(&mut self,dst:u32,len:usize){self.out(dst,len);}
}
mod bsp {
    pub mod ble_rf_tables;
    pub mod fm1_ble;
    pub mod fm1_ble_rf;
    pub mod fm1_cc;
    pub mod fm1_irq;
    pub mod fm1_rf_cal;
    pub mod fm1_time;
    pub mod fm1_wifi;
    pub mod fm1_wifi_wlc;
}
mod frames;
mod net;
mod network;
mod screens;
mod sha1hw;
mod wifi_crypto;
mod wifi_ip;
mod wifi_sta;
mod wifilist;

use bsp::fm1_time;
use kit::board::{board_init, board_restore};
use kit::canvas::{self, Canvas, DIM, GREEN, Plain, RED};
use kit::hw::{Reg, bit, sync_cpu};
use kit::keys::{self, Keys, NEXT, OCT_DOWN, OCT_UP, PLAY, PREV, REC};
use kit::log::Hex;
use kit::platform::{hal_delay_us, hal_timer_clock};
use kit::{Global, app, display, log, textentry};
use net::Radio;
use network::{Ap, Joined, OPEN, OTHER};
use wifilist::{List, PASS_LEAST, PASS_MOST, SSID_MOST, TEXT_MOST, until_zero};

const POLL_US: u32 = 10000;
const DELETE_HOLD_MS: u32 = 1500;
const BLINK_MS: u32 = 500;
const MOST_HEARD: usize = 24;
const TICKS_PER_MS: u32 = 24000;


kit::app!(main);

/// What's to say, if anything.
type Note = Option<&'static str>;

fn bytes(note: Note) -> &'static [u8] {
    note.unwrap_or("").as_bytes()
}

struct State {
    list: List,
    heard: [Ap; MOST_HEARD],
    heard_count: usize,
    /// The file as read, for a save to change in place (wifilist.rs), and what's written.
    text: [u8; TEXT_MOST],
    out: [u8; TEXT_MOST],
    text_n: usize,
    /// Why the file can't be changed here.
    locked: Note,
    keys: Keys,
    board: u32,
    lsb: u32,
    clock_byte: u32,
    given_lsb: u32,
    /// What's being typed, ending in a zero.
    typed: [u8; PASS_MOST + 1],
    /// The layer keys last drawn while typing.
    type_shown: u32,
}

static STATE: Global<State> = Global::new(State {
    list: List::new(),
    heard: [Ap::new(); MOST_HEARD],
    heard_count: 0,
    text: [0; TEXT_MOST],
    out: [0; TEXT_MOST],
    text_n: 0,
    locked: None,
    keys: Keys { piano: 0, piano_pressed: 0, buttons: 0, buttons_pressed: 0 },
    board: 0,
    lsb: 0,
    clock_byte: 0,
    given_lsb: 0,
    typed: [0; PASS_MOST + 1],
    type_shown: 0,
});

struct App {
    s: &'static mut State,
    canvas: &'static mut Canvas,
    radio: Radio,
}

/// Typing: its page.
struct Typing {
    title: &'static [u8],
    network: [u8; SSID_MOST + 1],
    placeholder: &'static [u8],
    note: Note,
    most: usize,
    blink_ms: u32,
}

// ---- the clock ----

// The datasheet rates the AC7911B for 320 MHz. m-bootloader, as M-VAVE's FM-1 firmware up to V15, starts an app from
// the card at 360 (PLL1 2/3 of 540), and there, with the radio on, the key's hashing went wrong in the store
// experiment. V16 went back to 320. So from 360, the system clock moves to 2/3 of PLL0's 480 MHz, 320, with LSB 53, and
// back before returning.
const CLK_CON: Reg = Reg::at::<0x1000c>();
const CLK_SEL: Reg = Reg::at::<0x10014>();

fn clock_set(byte: u32) {
    CLK_CON.clear(bit(8));
    sync_cpu();
    CLK_SEL.write((CLK_SEL.read() & !255) | byte);
    sync_cpu();
    CLK_CON.set(bit(8));
    sync_cpu();
}

fn clock_320(s: &mut State, lsb_mhz: u32) -> u32 {
    s.given_lsb = lsb_mhz;
    s.clock_byte = CLK_SEL.read() & 255;
    if s.clock_byte != 6 {
        return lsb_mhz;
    }
    clock_set(2);
    hal_timer_clock(53);
    53
}

fn clock_back(s: &State) {
    if s.clock_byte != 6 {
        return;
    }
    clock_set(6);
    hal_timer_clock(s.given_lsb);
}

// ---- typing ----

fn name_ok(s: &[u8]) -> Note {
    if wifilist::ssid_ok(s) { None } else { Some("Type its name") }
}

/// Empty for an open network.
fn pass_ok(s: &[u8]) -> Note {
    let n = s.len();
    if n != 0 && n < PASS_LEAST {
        Some("At least 8 characters")
    } else if n > PASS_MOST {
        Some("At most 63 characters")
    } else {
        None
    }
}

fn ok_keys(board: u32) -> &'static [u8] {
    if board == 2 { b"SEQ PLAY OK" } else { b"PLAY OK" }
}

/// Joins, showing each step: why it failed, or None. r.step is where it got to.
fn test(radio: &mut Radio, canvas: &mut Canvas, ssid: &[u8], pass: &[u8], r: &mut Joined) -> Note {
    let why = radio.join(
        ssid,
        pass,
        |step| {
            screens::test(canvas, ssid, step, false, None, &Joined::default(), b"Testing", DIM, b"");
            canvas.send_all(&mut Plain);
        },
        r,
    );
    log!("test ", ssid, ": ", why.unwrap_or("joined"));
    why
}

/// A copy of a name, ending in a zero, that the list changing doesn't change.
fn name_copy(ssid: &[u8]) -> [u8; SSID_MOST + 1] {
    let mut out = [0u8; SSID_MOST + 1];
    let n = ssid.len().min(SSID_MOST);
    out[..n].copy_from_slice(&ssid[..n]);
    out
}

impl App {
    fn next_press(&mut self, mut tick: impl FnMut(&mut App, u32)) {
        loop {
            hal_delay_us(POLL_US);
            app::feed();
            keys::scan(&mut self.s.keys);
            tick(self, POLL_US / 1000);
            if self.s.keys.piano_pressed != 0 || self.s.keys.buttons_pressed != 0 {
                return;
            }
        }
    }

    fn wait_press(&mut self) {
        self.next_press(|_, _| {});
    }

    fn pressed(&self, key: u32) -> bool {
        self.s.keys.buttons_pressed & key != 0
    }

    fn send_all(&mut self) {
        self.canvas.send_all(&mut Plain);
    }

    // ---- typing ----

    fn draw_type(&mut self, t: &Typing) {
        let k = self.s.keys;
        screens::typing(
            self.canvas,
            self.s.board,
            t.title,
            until_zero(&t.network),
            until_zero(&self.s.typed),
            t.placeholder,
            textentry::layer(k.buttons),
            k.piano,
            t.blink_ms < BLINK_MS,
            bytes(t.note),
        );
        self.send_all();
    }

    /// Redraws while the layer keys change, which are held rather than pressed, and blinks the cursor.
    fn type_tick(&mut self, t: &mut Typing, ms: u32) {
        let layers = self.s.keys.buttons & (OCT_DOWN | OCT_UP);
        let was = t.blink_ms < BLINK_MS;
        t.blink_ms = (t.blink_ms + ms) % (2 * BLINK_MS);
        if layers != self.s.type_shown || (t.blink_ms < BLINK_MS) != was {
            self.s.type_shown = layers;
            self.draw_type(t);
        }
    }

    /// Typing into typed, which holds the text to start from: false if cancelled. ok() says what's wrong, or None.
    fn type_text(
        &mut self,
        title: &'static [u8],
        network: &[u8],
        placeholder: &'static [u8],
        most: usize,
        ok: fn(&[u8]) -> Note,
    ) -> bool {
        let mut t = Typing { title, network: name_copy(network), placeholder, note: None, most, blink_ms: 0 };
        self.draw_type(&t);
        loop {
            self.next_press(|app, ms| app.type_tick(&mut t, ms));
            if self.pressed(REC) {
                return false;
            }
            t.note = None;
            if self.pressed(PLAY) {
                t.note = ok(until_zero(&self.s.typed));
                if t.note.is_none() {
                    return true;
                }
            }
            let k = self.s.keys;
            textentry::type_keys(&mut self.s.typed, t.most, k.piano_pressed, textentry::layer(k.buttons));
            t.blink_ms = 0;
            self.draw_type(&t);
        }
    }
    fn show_result(&mut self, ssid: &[u8], why: Note, r: &Joined, bar_top: &[u8], bar_colour: u16, bar_keys: &[u8]) {
        screens::test(self.canvas, ssid, r.step, true, why.map(str::as_bytes), r, bar_top, bar_colour, bar_keys);
        self.send_all();
        loop {
            self.wait_press();
            if self.pressed(PLAY | REC) {
                break;
            }
        }
    }


    fn finish(&mut self) {
        self.radio.off();
        board_restore();
        clock_back(self.s);
    }
    fn run(&mut self) {
        let mut name=[0;33];
        load_config(&mut name,&mut self.s.typed);
        if name[0]==0 {
            self.s.typed.fill(0);
            if !self.type_text(b"SSID",b"",b"Network name",SSID_MOST,name_ok){return}
            name=name_copy(until_zero(&self.s.typed));
            self.s.typed.fill(0);
            if !self.type_text(b"Password",until_zero(&name),b"Empty for open",PASS_MOST,pass_ok){
                self.s.typed.fill(0);
                return
            }
        }
        let ssid=until_zero(&name);
        if !wifilist::ssid_ok(ssid)|| !wifilist::pass_ok(until_zero(&self.s.typed)){return}
        let mut r=Joined::default();
        let why=test(&mut self.radio,self.canvas,ssid,until_zero(&self.s.typed),&mut r);
        self.s.typed.fill(0);
        if why.is_some() || !self.radio.bind_probe() {
            self.show_result(ssid,why.or(Some("UDP failed")),&r,b"Error",RED,b"REC exit");
            return
        }
        self.radio.take_tcp();
        let (tcp,buf)=unsafe{(TCP.get(),BUF.get())};
        tcp.listen(80,1460,1460);
        tcp.ip=self.radio.address();
        tcp.rand=Some(bsp::fm1_ble::rng32);
        let mut requests=[http::EMPTY;tcp::CONNS];
        let mut session=wire::Session::new();
        let key=access();
        screens::portal(self.canvas,tcp.ip,&key);
        self.send_all();
        let mut ticks=0;
        let mut done=false;
        while !self.radio.lost() {
            app::feed();
            let ms=self.radio.now_ms();
            let ip=tcp.ip;
            self.radio.serve(8,&mut |seg,src,p|tcp.rx(seg,ms,src,ip,p),&mut |seg,src,port,p| {
                if let Some(ack)=session.feed((src,port),p){seg.udp(37111,src,port,&ack);}
            });
            http::poll(tcp,&mut self.radio.segments(),&mut requests,buf,&key);
            tcp.poll(&mut self.radio.segments(),ms);
            if !done && session.next==1600 {
                done=true;
                let mut label=*b"CRC 00000000";
                for i in 0..8 {label[11-i]=b"0123456789ABCDEF"[((session.crc()>>(4*i))&15) as usize];}
                screens::test(self.canvas,ssid,r.step,true,None,&r,&label,GREEN,b"REC exit");
                self.send_all();
            }
            hal_delay_us(500);
            ticks+=1;
            if ticks==20 {
                ticks=0;
                keys::scan(&mut self.s.keys);
                if self.pressed(REC){break}
            }
        }
        log!("chunks ",session.next as u32," crc ",Hex(session.crc(),8));
        self.radio.leave();
    }
}
fn main(lsb_mhz: u32) -> i32 {
    // Safety: each is taken here once, the only reference to it.
    let (s, canvas, radio) = unsafe { (STATE.get(), canvas::claim(), Radio::claim()) };
    s.lsb = clock_320(s, lsb_mhz);
    s.board = app::board();
    if s.board == 0 {
        // Its pins aren't known, so nothing is touched.
        log!("which board this is isn't known");
        clock_back(s);
        return 1;
    }
    log!("board ", s.board, ", LSB ", s.lsb, " MHz (given ", lsb_mhz, ")");
    // TIMER4, which the delete's hold and the cursor's blink read, may not be running yet.
    fm1_time::init();
    board_init(s.board == 2);
    keys::init(s.board == 2);
    display::init(s.board);
    canvas.forget();
    let mut app = App { s, canvas, radio };
    app.run();
    app.finish();
    0
}
