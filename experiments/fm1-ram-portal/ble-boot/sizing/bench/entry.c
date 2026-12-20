#if LAB==6
#include "boot_lzma.h"
__attribute__((used,section(".lab_entry"))) int lab_entry(uint8_t *out,unsigned size,const uint8_t *in,unsigned n,uint16_t *probs){
    return boot_lzma(out,size,in,n,probs);
}
#else
/* PI32v2 link experiment ONLY. No target startup, IRQ or clock handoff validation. */
__attribute__((used,section(".lab_entry"))) void lab_entry(unsigned mhz) {
    for(unsigned i=0;i<(unsigned)(_rt_end-_rt_start);i++) _rt_start[i]=_rt_load[i];
    for(unsigned i=0;i<(unsigned)(_data_end-_data_start);i++) _data_start[i]=_data_load[i];
    for(uint32_t *q=_bss_start;q<_pool_end;q++) *q=0;
#if LAB == 0
    static volatile unsigned seen;
    seen = mhz;
    lcd_init();
    lcd_fill(0,0,240,240,mhz ? 0x07e0 : 0xf800);
    return;
#else
    fm1_time_init();
    lcd_init();
    lcd_fill(0,0,240,240,0);
    fm1_input_init();
    ble_start();
    app_ui_init();
    for (;;) {
        ble_poll();
#if FM1B_WIFI
        wifi_poll();
#endif
#if FM1B_BLE_REMOTE
        const uint8_t *p; uint32_t n;
        if (br_frame(&p,&n)) {
            br.route=1;
            app_sysex(p,n);
            br.route=0;
            br_done();
        }
#endif
    }
#endif
}

#endif
