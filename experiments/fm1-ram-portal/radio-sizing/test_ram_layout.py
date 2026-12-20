import unittest

from ram_layout import check, disjoint


class Layout(unittest.TestCase):
    def test_phase_reuse(self):
        check(2512, 0x90E4, 0xB8C0, 17195)
        check(2512, 0x933C, 0xBA50, 17601, size=131072)
        check(2512, 0x9380, 0xBA50, 0x4500, size=16)

    def test_conflicts(self):
        for change in (dict(early_clear=True), dict(updater=True), dict(vectors=True),
                       dict(stopped=False), dict(size=15), dict(size=131073),
                       dict(dest=0x28000), dict(probs=0xE72C), dict(bss=0xA7FF)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(2512, 0x90E4, 0xB8C0, 17195, **change)
        for init, end, pack in ((0x9381, 0xB8C0, 17195), (0x90E4, 0x16801, 17195),
                                (0x90E4, 0xB8C0, 0x4501)):
            with self.assertRaises(ValueError):
                check(2512, init, end, pack)

    def test_original(self):
        for end in (0xA1A8, 0xA590):
            with self.assertRaises(ValueError):
                disjoint(stage1=(0x29D4, end), main=(0x9800, 0xA800))


if __name__ == "__main__":
    unittest.main()
