// SPDX-License-Identifier: MPL-2.0
#include "ble_midi.h"
#include <assert.h>
struct sink { uint32_t *out, n; };
static void push(void *ctx, uint32_t word, uint16_t ts) {
    (void)ts;
    struct sink *s=ctx;
    assert(s->n<91);
    s->out[s->n++]=word;
}
uint32_t codec(const uint32_t *words, uint32_t n, uint16_t cap, uint32_t *out){
    uint8_t buf[244];
    struct ble_midi_enc e={0};
    struct ble_midi_dec d={0};
    struct sink s={out,0};
    assert(cap<=sizeof buf);
    ble_midi_enc_begin(&e,buf,cap);
    for(uint32_t i=0;i<n;i++) {
        int r=ble_midi_enc_add(&e,words[i],42);
        if(!r){
            assert(ble_midi_dec(&d,buf,ble_midi_enc_len(&e),push,&s));
            ble_midi_enc_begin(&e,buf,cap);
            r=ble_midi_enc_add(&e,words[i],42);
        }
        assert(r==1);
    }
    assert(ble_midi_dec(&d,buf,ble_midi_enc_len(&e),push,&s));
    return s.n;
}
