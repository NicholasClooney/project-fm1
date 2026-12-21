/* M83 prototype, device side (fm1-base plat.h only): the UDP glue and the handoff. Included by the app's app.c in the
 * measuring build. The handoff does what the platform's own plat_restart does before a reboot (app_panic, audio stop,
 * clock restore) minus the reboot; those three are the platform's to supply, so here only what plat.h exposes. */
#include "m83_entry.c"

/* the pin: the build script writes the real length and hash of the flasher it measures; these are stand-ins */
#ifndef M83_PIN_LEN
#define M83_PIN_LEN 94312u
#endif
const uint32_t m83_pin_len = M83_PIN_LEN;
const uint8_t m83_pin_sha256[32] = {M83_PIN_BYTES};

static uint32_t m83_peer_ip;
static uint16_t m83_peer_port;

static void m83_udp_rx(void *ctx, uint32_t src_ip, uint16_t src_port, const uint8_t *p, uint32_t n, int64_t at_us)
{
    uint8_t r[8];
    uint32_t rn = m83_rx(p, n, (uint32_t)(at_us / 1000), r);
    (void)ctx;
    if (rn) {
        m83_peer_ip = src_ip;
        m83_peer_port = src_port;
        (void)plat_net_udp_send(M83_PORT, src_ip, src_port, r, rn);
    }
}

/* the user chose "wireless update": the audio engine must already be stopped (its pool is where the image lands) */
void m83_entry_start(uint16_t code)
{
    plat_wifi_on(1);
    (void)plat_net_udp_open(M83_PORT, m83_udp_rx, 0);
    m83_arm(code, plat_ms());
}

__attribute__((noinline, noreturn)) static void m83_handoff(void)
{
    plat_net_udp_close(M83_PORT);
    plat_wifi_on(0);                               /* the radio is NOT quiesced by this: see the research note */
    __asm__ volatile("cli" ::: "memory");          /* interrupts off (fm1_irq_off) */
    ((void (*)(void))(uintptr_t)M83_BASE)();       /* byte zero of the flasher; MB's contract adds the clock and sync */
    for (;;) {}
}

void m83_entry_poll(void)
{
    m83_tick(plat_ms());
    if (m83_state() == M83_READY)
        m83_handoff();
}
