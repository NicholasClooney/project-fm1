import hashlib
import unittest

from . import factory_bank as fb


class FactoryBankTest(unittest.TestCase):
    def test_expand_literals_and_copies(self):
        # 3 literals, then copy 3 bytes from distance 3 (token 128 = length 3), then a long-distance copy
        self.assertEqual(fb.expand(bytes([1, 2, 3, 128, 3])), bytes([1, 2, 3, 1, 2, 3]))
        far = bytes(range(100)) + bytes([128 + 1, 128 | (200 & 127), 200 >> 7])  # length 4, distance 200 > 100: invalid
        with self.assertRaises(IndexError):
            fb.expand(far)
        lit = bytes([5] * 100) + bytes([128, 100 & 127 | 128, 100 >> 7])  # distance 100 via the two-byte form
        self.assertEqual(fb.expand(lit), bytes([5] * 103))

    def test_decode_checks_the_pinned_hash(self):
        text = "/* VMEM SHA-256: %s */\nstatic const uint8_t factory_packed[] = {\n 1,2,3,128,3 };"
        good = fb.decode(text % hashlib.sha256(bytes([1, 2, 3, 1, 2, 3])).hexdigest())
        self.assertEqual(good[0], bytes([1, 2, 3, 1, 2, 3]))
        with self.assertRaises(ValueError):
            fb.decode(text % ("0" * 64))

    def test_a_missing_pinned_hash_fails_unless_allowed(self):
        text = "static const uint8_t factory_packed[] = {\n 1,2,3,128,3 };"
        with self.assertRaises(ValueError):
            fb.decode(text)
        self.assertEqual(fb.decode(text, allow_unpinned=True), (bytes([1, 2, 3, 1, 2, 3]), None))

    def test_unpack_voice_places_fields(self):
        v = bytearray(128)
        v[0:11] = bytes(range(1, 12))
        v[11] = (2 << 2) | 1
        v[12] = (5 << 3) | 3
        v[13] = (6 << 2) | 2
        v[14] = 77
        v[15] = (9 << 1) | 1
        v[16] = 33
        v[110], v[111], v[117] = 19, (1 << 3) | 4, 24
        v[118:128] = b"PIANO 1   "
        o = fb.unpack_voice(bytes(v))
        self.assertEqual(list(o[0:11]), list(range(1, 12)))
        self.assertEqual((o[11], o[12], o[13], o[20]), (1, 2, 3, 5))
        self.assertEqual((o[14], o[15], o[16], o[17], o[18], o[19]), (2, 6, 77, 1, 9, 33))
        self.assertEqual((o[134], o[135], o[136], o[144]), (19, 4, 1, 24))
        self.assertEqual(fb.name_of(o), "PIANO 1")


if __name__ == "__main__":
    unittest.main()
