import unittest
from temperature_control import TemperatureController

class ControllerTests(unittest.TestCase):
    def test_median_filters_outlier(self):
        c = TemperatureController(window=3)
        for t in (70, 71, 110):
            result = c.add_reading(t)
        self.assertEqual(result, 71)
        self.assertEqual(len(c.samples), 3)

    def test_rolling_window_bounded(self):
        c = TemperatureController(window=3)
        for t in (60, 61, 62, 63):
            c.add_reading(t)
        self.assertEqual(list(c.samples), [61, 62, 63])

    def test_heat_hysteresis(self):
        c = TemperatureController(hysteresis=1)
        self.assertFalse(c.demand('heat', 71.5, 72))
        self.assertTrue(c.demand('heat', 71, 72))
        self.assertTrue(c.demand('heat', 71.8, 72))
        self.assertFalse(c.demand('heat', 72, 72))

    def test_cool_hysteresis(self):
        c = TemperatureController(hysteresis=1)
        self.assertFalse(c.demand('cool', 72.5, 72))
        self.assertTrue(c.demand('cool', 73, 72))
        self.assertTrue(c.demand('cool', 72.2, 72))
        self.assertFalse(c.demand('cool', 72, 72))

    def test_off_clears_demand(self):
        c = TemperatureController()
        c.demand('heat', 60, 72)
        self.assertFalse(c.demand('off', 60, 72))

    def test_clamped_setpoint(self):
        c = TemperatureController()
        self.assertEqual(c.validate_setpoint(200), 90)
        self.assertEqual(c.validate_setpoint(-5), 50)

    def test_bad_readings(self):
        c = TemperatureController()
        for x in (float('nan'), float('inf'), '72', True):
            with self.subTest(x=x), self.assertRaises(ValueError):
                c.add_reading(x)

    def test_invalid_mode(self):
        with self.assertRaises(ValueError):
            TemperatureController().demand('fan', 72, 72)

    def test_invalid_configuration(self):
        with self.assertRaises(ValueError):
            TemperatureController(window=0)
        with self.assertRaises(ValueError):
            TemperatureController(hysteresis=0)

if __name__ == '__main__':
    unittest.main()
