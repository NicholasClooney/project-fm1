from dataclasses import replace
import unittest

from stage import CAP, LIMIT, ORDER, Policy, Refusal, Transaction, crc_hqx, sha256


def fixture(n=16, fill=0x31):
    body = bytes([fill]) * (n-8)
    return body + b'APP1' + crc_hqx(body, 0).to_bytes(2, 'little') + b'\1\1'


def pin(data):
    return Policy(1, len(data), sha256(data).digest(),
                  ((0x50000, 0x51000), (0x51000, 0x52000), (0x52000, LIMIT)))


def load(data, policy=None):
    t = Transaction(policy or pin(data), 9)
    for i in range(0, len(data), 16):
        t.write(9, i, data[i:i+16])
    return t


def advance(t, stop=len(ORDER)):
    for i, op in enumerate(ORDER[:stop]):
        answer = t.observe(9, i, op, confirmed=True)
    return answer if stop else None


class Study(unittest.TestCase):
    def test_lengths(self):
        for n in (16, 65537, 90112, CAP):
            t = load(fixture(n))
            self.assertEqual(t.ram[n:], b'\xa5'*(CAP-n))
            self.assertEqual(advance(t), (0x01c30000, 60))
            self.assertTrue(t.rescue)
            self.assertRaises(Refusal, advance, t)
            self.assertEqual(t.calls, 1)
        for n in (15, CAP+1, 2**32+16):
            self.assertRaises(Refusal, Transaction, replace(pin(fixture()), length=n), 9)

    def test_map(self):
        p = pin(fixture())
        for bad in ((0x30000, 0x31000), (0x51000, 0x51004), (0x50001, 0x50004),
                    (0x52000, LIMIT+1), (0x40000, 0x40000), (0xa800, 0xa810)):
            self.assertRaises(Refusal, Transaction, replace(p, runtime=(bad,)+p.runtime[1:]), 9)
        self.assertRaises(Refusal, Transaction, replace(p, runtime=()), 9)

    def test_trailer_and_pin(self):
        data = fixture()
        for i in range(8, 16):
            broken = bytearray(data)
            broken[i] ^= 1
            self.assertRaises(Refusal, advance, load(bytes(broken)))
        self.assertRaises(Refusal, advance, load(fixture(fill=32), pin(data)))
        t = load(data)
        advance(t, len(ORDER)-1)
        t.ram[:16] = fixture(fill=32)
        self.assertRaises(Refusal, t.observe, 9, 15, 'spy', confirmed=True)
        self.assertEqual(t.calls, 0)

    def test_fault_at_every_step(self):
        for i, op in enumerate(ORDER):
            for epoch, tick, event, known, fault in (
                    (8, i, op, True, None), (9, 500, op, True, None),
                    (9, i, 'skip', True, None), (9, i, op, False, None),
                    (9, i, op, True, 'reset'), (9, i, op, True, 'late dma')):
                t = load(fixture())
                advance(t, i)
                self.assertRaises(Refusal, t.observe, epoch, tick, event,
                                  confirmed=known, fault=fault)
                self.assertTrue(t.rescue)
                self.assertEqual((t.calls, t.offset), (0, 0))
                self.assertRaises(Refusal, t.write, 9, 0, fixture())

    def test_chunks(self):
        for args in ((8, 8, b'x'), (9, 0, b'x'), (9, 9, b'x'), (9, 8, b''),
                     (9, 8, bytes(9)), (9, 8, bytes(17)), (9, 2**32+8, b'x')):
            t = Transaction(pin(fixture()), 9)
            t.write(9, 0, fixture()[:8])
            self.assertRaises(Refusal, t.write, *args)
        self.assertRaises(Refusal, advance, Transaction(pin(fixture()), 9))
