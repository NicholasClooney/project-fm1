#ifndef M61_IO_H
#define M61_IO_H
/* Synthetic register messages only. Zero initialize each independent trial. */
typedef struct {
    int (*access)(void *ctx, unsigned write, unsigned reg, unsigned *word);
    void *ctx;
    unsigned failed;
} M61IO;
int m61_spi(M61IO *io, unsigned key, unsigned value);

typedef struct {
    unsigned response, reuse, uncertainty, guard;
    unsigned detect, gap, contention, rx, event, commit;
} M61Costs;
int m61_poll(const M61Costs *us);

enum M61Action { M61_SUBMIT, M61_BEAT, M61_COMPLETE, M61_VISIBLE, M61_STOP, M61_IDLE };
typedef struct {
    unsigned base, live_end, slot;
    unsigned phase, covered;
} M61DMA;
int m61_dma(M61DMA *d, enum M61Action action, unsigned decoded, unsigned size, unsigned write);
#endif
