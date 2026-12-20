import struct, unittest
import slot_image as s


def app(body=b"\x01\x02" * 8, board=1, fmt=1):
    return body + b"APP1" + struct.pack("<HBB", s.crc16(body), board, fmt)


class SlotImage(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(s.build(app()), app())

    def test_pad(self):
        self.assertEqual(len(s.build(app(), pad=True)), s.SLOT_SIZE)

    def test_rejects(self):
        for bad in (b"short", app(board=2), app(fmt=2), app()[:-1] + b"\x00" + b"x",
                    app(b"\0" * (s.SLOT_SIZE + 2))):
            with self.assertRaises(ValueError):
                s.build(bad)

    def test_crc(self):
        a = bytearray(app()); a[0] ^= 1
        with self.assertRaises(ValueError):
            s.build(bytes(a))


if __name__ == "__main__":
    unittest.main()
