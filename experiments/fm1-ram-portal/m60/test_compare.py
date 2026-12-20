import unittest
from m60.compare import IMAGE, ble, compare


class Model(unittest.TestCase):
    def test_same_event(self):
        self.assertEqual(ble(IMAGE, 1, 0, 1), (5632, 5632, 5633))
        self.assertEqual(ble(IMAGE, 1, 0), (5632, 704, 5633))

    def test_wait_includes_final_ack(self):
        self.assertEqual(ble(IMAGE, 1, 1, 1).events, 11264)
        self.assertEqual(ble(IMAGE, 1, 1).events, 6336)
        self.assertEqual(ble(IMAGE, 4, 2).events, 2816)

    def test_partial_window_and_event(self):
        self.assertEqual(ble(129, 3, 0), (9, 2, 5))
        self.assertEqual(ble(128, 12, 0), (8, 1, 2))

    def test_threshold(self):
        def run(setup):
            return compare(32768, 8192, 57344, 10, 1, 0, setup, 0, 100000, .1)
        rows = run(4)
        self.assertEqual(rows["reload"][1], IMAGE)
        self.assertEqual(rows["reuse"][1], IMAGE - 8192)
        self.assertAlmostEqual(rows["reuse"][2], 20.49 + 4 + .8192)
        for path in ("reuse", "reload"):
            for target, limit in zip(("A", "packed"), rows[path][3]):
                self.assertAlmostEqual(run(limit)[path][2], rows[target][2])
                self.assertGreater(run(limit+.01)[path][2], rows[target][2])

    def test_no_savings(self):
        rows = compare(IMAGE, 0, 50000, 10, 1, 0, 0, 0, 100000, 0)
        self.assertLess(max(rows["reload"][3]), 0)

    def test_invalid(self):
        for args in ((0, 1, 0), (1, 0, 0), (1, 1, -1)):
            with self.assertRaises(ValueError):
                ble(*args)
        for reuse, rate in ((129, 1), (0, 0), (0, float("nan"))):
            with self.assertRaises(ValueError):
                compare(128, reuse, 50000, 10, 1, 0, 0, 0, rate, 0)

    def test_link_sizes_and_decoder(self):
        for layer, count in ((45332, 2834), (52376, 3274), (31266, 1955), (36029, 2252)):
            self.assertEqual(ble(layer, 1, 0).packets, count)
        rows = compare(31266, 0, 57344, 10, 1, 0, 1, 3, 100000, .1, .1)
        self.assertAlmostEqual(rows["reload"][2], 24.56112)
        self.assertAlmostEqual(rows["reload"][3][1], 15.38888)
