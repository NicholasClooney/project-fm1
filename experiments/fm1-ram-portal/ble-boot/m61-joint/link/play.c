// Sizing only. A synthetic caller supplies one step, never a jump target.
#include "stage.c"
typedef unsigned char B;
typedef unsigned U;
int rf_entry(U, const B *const *, B *, U, U);

static volatile struct {
    const Event *event;
    const B *const *records;
    B *data;
    U command, length, arg;
    int result;
} mock;

void play_entry(void) {
    U cmd = mock.command;
    if (cmd == 8)
        mock.result = run(mock.event);
    else
        mock.result = rf_entry(cmd, mock.records, mock.data, mock.length, mock.arg);
}
