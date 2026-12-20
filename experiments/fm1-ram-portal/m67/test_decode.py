"""Host-only M67 boundary tests."""
import struct
import unittest
from binascii import crc_hqx

from decode import STARTUP, decode, pack


def frame(tokens, body):
    return struct.pack('<HHH', 6+len(tokens), len(body), crc_hqx(body, 0)) + tokens


class DecodeTests(unittest.TestCase):
    def test_header_overwritten_and_overlapping_backrefs(self):
        body = bytes(range(256))*2 + b'x'*513
        stream = pack(body)
        self.assertEqual(decode(stream, len(body))[0], body)

    def test_last_unread_token(self):
        body = b'x'*129 + b'y'
        stream = frame(b'\x00x\xff\x00\x00y', body)
        # Two bytes remain after expanding the 128-byte match.
        self.assertEqual(decode(stream, 130, STARTUP+131), (body, 0))
        with self.assertRaisesRegex(ValueError, 'collision'):
            decode(stream, 130, STARTUP+130)

    def test_malformed_tokens(self):
        for tokens, reason in ((b'\x80', 'missing distance'),
                               (b'\x80\x00', 'invalid distance'),
                               (b'\x02x', 'short literal'),
                               (b'\x00x\xff\x00', 'overflow'),
                               (b'\x00x', 'short output'),
                               (b'\x01xz', 'CRC')):
            with self.subTest(tokens=tokens), self.assertRaisesRegex(ValueError, reason):
                decode(frame(tokens, b'xy'), 2)

    def test_lengths(self):
        stream = pack(b'abc')
        for data, size in ((stream, 0), (stream, 4), (stream+b'x', 3), (stream[:-1], 3)):
            with self.assertRaises(ValueError):
                decode(data, size)
        with self.assertRaises(ValueError):
            decode(stream, 3, STARTUP+9)
