/* M83 prototype (measure, do not ship): a "wireless update" entry for an fm1-base app.
 * Receives the Wi-Fi RAM flasher image over UDP into RAM at its link address, checks it against a pinned SHA-256,
 * then hands off. The receiver core (m83_rx) is a pure function over one datagram, so the host test drives it
 * without a radio. Wire format: wifi/m83-fm1base-entry/README.md. */
#ifndef M83_ENTRY_H
#define M83_ENTRY_H
#include <stdint.h>

#ifndef M83_PORT
#define M83_PORT 4083u
#endif
#ifndef M83_BASE
#define M83_BASE 0x01C30000u          /* the flasher's link address (the slot MB loads into) */
#endif
#ifndef M83_MAX
#define M83_MAX 0x4F000u              /* [0x01C30000, 0x01C7F000): the flasher slot */
#endif
#ifndef M83_CHUNK
#define M83_CHUNK 448u                /* payload bytes per datagram (plat_net_udp_send: 512 B at most) */
#endif
#ifndef M83_ARM_MS
#define M83_ARM_MS 120000u            /* the entry listens this long after the user chose it on the panel */
#endif

enum { M83_OFF, M83_ARMED, M83_RECV, M83_READY, M83_FAIL };
enum { M83_T_BEGIN = 1, M83_T_DATA = 2, M83_T_ACK = 3 };
enum { M83_OK, M83_E_CODE, M83_E_LEN, M83_E_ORDER, M83_E_HASH, M83_E_STATE };

/* the pinned flasher image: set by the build of the firmware that carries the entry */
extern const uint32_t m83_pin_len;
#ifdef M83_HOST_TEST
extern uint8_t m83_pin_sha256[32];   /* the host test computes its pin at run time */
#else
extern const uint8_t m83_pin_sha256[32];
#endif

void m83_arm(uint16_t code, uint32_t now_ms);   /* the user chose "wireless update": show the code, listen */
int m83_state(void);
/* one datagram in, the reply (an ACK: 8 bytes) out; returns the reply length (0: none) */
uint32_t m83_rx(const uint8_t *p, uint32_t n, uint32_t now_ms, uint8_t *reply);
void m83_tick(uint32_t now_ms);                 /* the listening window ends */
void m83_sha256(const uint8_t *p, uint32_t n, uint8_t out[32]);

#endif
