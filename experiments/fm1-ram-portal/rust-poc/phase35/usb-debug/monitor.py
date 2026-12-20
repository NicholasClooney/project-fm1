"""Read bounded U1 records from stdin. Never echo unrecognized input."""
import re
import sys

FRAME = re.compile(
    rb"U1 (\d{1,10}) ([01]) (\d{1,7}) (\d{1,10}|-) (\d{1,10}|-) "
    rb"(\d{1,10}|-) (Lost|Replaced|Idle|ErrorAtFin|-) (\d{1,10}|-)\r?\n"
)


def monitor(stream):
    discard = False
    while line := stream.readline(96):
        if not line.endswith(b"\n"):
            discard = True
            continue
        if discard:
            discard = False
            continue
        match = FRAME.fullmatch(line)
        if not match:
            continue
        now, slot, count, last, reply, done, reason, end = (
            field.decode("ascii") for field in match.groups()
        )
        if int(count) > 1048576 or (reason == "-") != (end == "-"):
            continue
        if any(int(t) > 0xffffffff for t in (now, last, reply, done, end) if t != "-"):
            continue
        yield (f"ms={now} slot={slot} bytes={count} last={last} "
               f"Reply={reply} Done={done} stop={reason}@{end}")


if __name__ == "__main__":
    for record in monitor(sys.stdin.buffer):
        print(record, flush=True)
