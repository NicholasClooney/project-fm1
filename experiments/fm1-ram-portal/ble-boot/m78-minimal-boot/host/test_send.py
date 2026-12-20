import asyncio
import hashlib
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import send


class FakeTransport:
    """Records writes; can fail chosen call numbers to model a lost chunk."""

    def __init__(self, fail_calls=()):
        self.values, self.calls, self.fail_calls = [], 0, set(fail_calls)

    async def write(self, value):
        self.calls += 1
        if self.calls in self.fail_calls:
            raise OSError("write lost")
        self.values.append(value)


def reassemble(values, size):
    image = bytearray(size)
    for v in values:
        (offset,) = struct.unpack("<I", v[:4])
        image[offset:offset + len(v) - 4] = v[4:]
    return bytes(image)


class SendTests(unittest.TestCase):
    def test_chunking_covers_payload_in_order(self):
        p = send.stub_payload()
        values = list(send.chunk_writes(p))
        self.assertEqual(len(values), 64)
        self.assertTrue(all(len(v) <= 4 + send.CHUNK for v in values))
        self.assertEqual([struct.unpack("<I", v[:4])[0] for v in values], list(range(0, 1024, 16)))
        self.assertEqual(reassemble(values, len(p)), p)

    def test_short_tail_and_empty(self):
        values = list(send.chunk_writes(bytes(range(20))))
        self.assertEqual([len(v) - 4 for v in values], [16, 4])
        self.assertEqual(list(send.chunk_writes(b"")), [])

    def test_chunk_size_limit(self):
        with self.assertRaises(ValueError):
            list(send.chunk_writes(b"x", 17))

    def test_att_write_fits_mtu_23(self):
        # opcode 1 + handle 2 + value
        self.assertEqual(3 + len(next(send.chunk_writes(bytes(100)))), 23)

    def test_send_returns_sha_and_delivers_all(self):
        t = FakeTransport()
        p = send.stub_payload()
        digest = asyncio.run(send.send_payload(t, p))
        self.assertEqual(digest, hashlib.sha256(p).hexdigest())
        self.assertEqual(reassemble(t.values, len(p)), p)

    def test_retry_repeats_same_chunk(self):
        t = FakeTransport(fail_calls={3, 4})
        p = bytes(range(64))
        asyncio.run(send.send_payload(t, p))
        self.assertEqual(reassemble(t.values, 64), p)
        self.assertEqual(len(t.values), 4)

    def test_gives_up_after_retries(self):
        t = FakeTransport(fail_calls={1, 2, 3, 4})
        with self.assertRaises(OSError):
            asyncio.run(send.send_payload(t, b"abc", retries=3))

    def test_stub_payload_is_stable(self):
        # The image pins this digest; changing the generator changes the image.
        self.assertEqual(len(send.stub_payload()), 1024)
        self.assertEqual(send.stub_payload()[:8], bytes([3, 10, 17, 24, 31, 38, 45, 52]))

    def test_dry_run_needs_no_ble(self):
        self.assertEqual(send.main(["--dry-run"]), 0)

    def test_progress_reports_totals(self):
        seen = []
        asyncio.run(send.send_payload(FakeTransport(), bytes(40), progress=lambda a, b: seen.append((a, b))))
        self.assertEqual(seen[-1], (40, 40))


if __name__ == "__main__":
    unittest.main()
