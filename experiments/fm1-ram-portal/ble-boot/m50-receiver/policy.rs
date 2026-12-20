// Stage 1 policy, included after B's retained claim and BSS clear.
// Stage 0 already handled REC and verified unpacking.
{
    let play = board_hold(KEY_SELECT, 1000);
    board_restore();
    if play {
        unsafe extern "C" {
            fn rx_loop();
        }
        // Sizing link only. A returning receiver must never fall through to XIP.
        unsafe { rx_loop() };
        rom_download()
    }

    if !flash_init(1, 1) {
        rom_download()
    }
    // Exclusive work space in single-threaded startup.
    identify(unsafe { &mut WORK.get().0 });
    if flash_capacity() != 0x10_0000 || !flash_init(WIDTH, BAUD) {
        rom_download()
    }
    let key = UNIT_KEY.read();
    let width = flash_read_width();
    EFFECTIVE_WIDTH.set(width);
    if !formats::app_mount(&Chip, key, app(), header())
        || !hal_xip(app().base, key, width, BAUD)
        || !xip_crc()
    {
        rom_download()
    }

    let base = app().base;
    let entry = app().entry;
    *retained.bytes::<0xa0, _>() = header().bytes;
    contract::app(
        retained.bytes::<{ APP_CONTEXT - RETAINED }, _>(),
        base,
        key,
        TRIM.read(),
        &MAC.read(),
    );
    *retained.bytes::<0xd8, 12>() = [0; 12];
    display::release();
    board_restore();
    irq_off();
    sync_cpu();
    // Only the mounted and checked local XIP image supplies this entry.
    unsafe {
        core::mem::transmute::<usize, extern "C" fn(usize)>(entry as usize)(APP_CONTEXT)
    }
    rom_download()
}
