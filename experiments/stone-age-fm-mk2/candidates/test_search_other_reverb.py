import unittest

from candidates import search_other_reverb as sr


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class PlateauTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.p = sr.Plateau(self.clock, max_s=7200, window_s=1800, min_gain=0.005)

    def step(self, minutes, best):
        self.clock.t += minutes * 60
        return self.p.update(best)

    def test_keeps_going_while_improving(self):
        for i in range(1, 8):
            self.assertIsNone(self.step(10, 1.2 - 0.01 * i))

    def test_no_stop_before_window_is_full(self):
        self.assertIsNone(self.step(10, 1.0))
        self.assertIsNone(self.step(10, 1.0))
        self.assertIsNone(self.step(9, 1.0))

    def test_stops_on_plateau(self):
        self.step(5, 1.0)
        self.step(10, 0.9)
        self.step(10, 0.9)
        self.assertIsNone(self.step(10, 0.9))  # the 30 min window still reaches back to the 1.0
        self.assertIn("plateau", self.step(10, 0.8999))  # 15 min mark was 0.9: gained 0.0001

    def test_small_late_gain_still_plateau(self):
        self.step(5, 1.0)
        for _ in range(3):
            self.step(10, 1.0)
        self.assertIn("plateau", self.step(10, 0.996))

    def test_big_gain_resets(self):
        self.step(5, 1.0)
        self.step(20, 1.0)
        self.assertIsNone(self.step(15, 0.98))  # window back to the 5 min mark: gained 0.02

    def test_wall_cap(self):
        for i in range(1, 12):
            self.assertIsNone(self.step(10, 1.0 - 0.02 * i))
        self.assertIn("wall cap", self.step(10, 0.5))

    def test_hall_is_r408_reverb(self):
        self.assertEqual((sr.HALL["rt60"], sr.HALL["wet"], sr.HALL["delay_wet"]), (2.5, 0.9, 0.0))


if __name__ == "__main__":
    unittest.main()
