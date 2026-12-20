# Offline single-link peripheral

This freestanding LE 1M model exchanges synthetic LL PDUs with one virtual
central. It has no hardware backend. Run the host regression from the experiment.

```sh
mkdir -p scratch
clang -std=c11 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all ble-boot/m68-peripheral/ll/{ll,check}.c -o scratch/ll-check
scratch/ll-check
```

Use [ll.h](ll.h) with [ll.c](ll.c) alone for joint sizing. Supply a valid static
random address and AD bytes. Call ll_step with null input to advertise on
37/38/39 at offsets 0/2/4 ms every 20 ms. Inject received packets at their
end time, with the matching channel, access address and CRCInit. The caller
checks CRC and handles whitening. Output time is TX start. Use monotonic
modulo-2^32 microseconds and poll before gaps reach 2^31 us. Keep input and
output separate.

CONNECT_IND selects CSA #1. The first window starts at request end plus
(1 + WinOffset) × 1250 us. This model expires an unsynced connection at
the first window **start** plus six intervals, excluding the seventh window.
It compares packet end time against this exclusive deadline. This is a
model choice, not a specification claim. After sync the deadline is the
last accepted packet end (including duplicates) plus supervision timeout. Read next and channel after polling past missed windows
(allow 296 us for packet completion). One exchange per event, exact anchors
after sync, fixed 150 us turnaround. A queued frame survives retries until
acknowledged. Drain RX with ll_recv. A full slot withholds NESN advancement.
Local disconnect resets both queues. Peer LL_TERMINATE_IND gets a final reply.
An unacknowledged in-flight PDU is repeated with the same SN. Otherwise
the reply is empty, even with new data queued. No request is accepted
during the 1000 us restart delay or until a fresh advertisement opens a
request window.

A 5000-event central derives SN and NESN from received replies, dropping
every seventh request and every fifth event’s reply while delaying RX drains.
Tests also cover malformed requests, window boundaries, clock and channel wrap,
sparse remapping, lost responses and events, duplicate suppression, queue
pressure, timeouts and disconnect. This is a sizing subset. No scanning,
advertising jitter, full access-address validation, drift, encryption,
fragmentation, connection updates or other control procedures. Only complete
basic frames up to 27 bytes (23 payload) fit. No interoperability claim.
