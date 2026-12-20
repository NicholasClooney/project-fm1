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


class ImageTests(unittest.TestCase):
    bss = (1, 8, 3, 0x1c06f40, 0, 1656)
    payload = (6, 8, 3, 0x1c30000, 0, 90112)

    @staticmethod
    def fixture(*sections):
        names = b'\0.bss\0.payload\0.extra\0'
        count = 2 + len(sections)
        data = bytearray(52 + 40*count)
        data[:6] = b'\x7fELF\x01\x01'
        struct.pack_into('<I', data, 32, 52)
        struct.pack_into('<HHH', data, 46, 40, count, 1)
        struct.pack_into('<6I', data, 92, 0, 3, 0, 0, len(data), len(names))
        for i, section in enumerate(sections, 2):
            struct.pack_into('<6I', data, 52+40*i, *section)
        return data + names

    def test_exact_nobits_pair(self):
        from hashlib import sha256
        from unittest.mock import patch
        from decode import RAW, image

        # Isolate section checks from the independent full-lto digest.
        with patch('decode.IMAGE_SHA', sha256(bytes(RAW)).hexdigest()):
            self.assertEqual(image(self.fixture(self.bss, self.payload)), bytes(RAW))
            for sections in [
                (self.bss,), (self.payload,),
                (self.bss, (6, 8, 3, 0x1c075b8, 0, 90112)),
                ((1, 8, 3, 0x1c075b8, 0, 1656), self.payload),
                (self.bss, self.payload, (15, 8, 3, 0x1c075b8, 0, 4)),
                (self.bss, self.payload, self.payload),
                (self.bss, (6, 8, 3, 0x1c30000, 0, 90111)),
                (self.bss, (15, 8, 3, 0x1c30000, 0, 90112)),
                (self.bss, (6, 8, 0, 0x1c30000, 0, 90112)),
            ]:
                with self.subTest(sections=sections), self.assertRaisesRegex(ValueError, 'NOBITS'):
                    image(self.fixture(*sections))
