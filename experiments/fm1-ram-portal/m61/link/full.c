// One synthetic PLAY step. Includes M57 once via the shutdown gate.
#include "../shutdown/shutdown.c"

int m61_rf(unsigned start, const unsigned char *const rec[]);
static struct {
    volatile unsigned command, evidence, hazards;
    volatile int result;
    volatile Event event;
    unsigned char a[2], b[7], c[20];
} mock;

void play_entry(void) {
    const unsigned char *records[] = {mock.a, mock.b, mock.c};
    unsigned cmd = mock.command;
    if (cmd <= 1) {
        mock.result = m61_rf(cmd, cmd ? records : 0);
        return;
    }
    Event snapshot = mock.event;
    Event *e = &snapshot;
    if (e->op < STOP_INPUT)
        mock.result = run(e);
    // Validate the original timestamp before narrowing to the gate ABI.
    else if (e->fault || !e->confirmed || e->now >= 500)
        mock.result = close_session(false);
    else
        mock.result = m61_shutdown(e->epoch, (unsigned)e->now, e->op,
                                   mock.evidence, mock.hazards);
}
