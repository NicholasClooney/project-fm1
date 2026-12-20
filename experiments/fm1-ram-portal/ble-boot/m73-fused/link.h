#ifndef M73_LINK_H
#define M73_LINK_H
#include "../m53-boot/protocol/link.h"

// Input is a complete 5..27 byte basic frame in l->rx.
unsigned m73_dispatch(Link *l, unsigned length, uint8_t out[27]);
#endif
