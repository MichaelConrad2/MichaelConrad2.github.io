"""Automated tests: python -m unittest -v"""
import unittest
from thermostat import Thermostat, Mode, celsius_to_fahrenheit

class ThermostatTests(unittest.TestCase):
    def test_mode_cycle(self):
        t = Thermostat()
        self.assertEqual([t.cycle_mode() for _ in range(3)], [Mode.HEAT, Mode.COOL, Mode.OFF])
    def test_heat(self):
        t = Thermostat(); t.cycle_mode()
        self.assertEqual(t.evaluate(70).led_red, "pulse")
        self.assertEqual(t.evaluate(73).led_red, "solid")
        self.assertEqual(t.evaluate(70).led_blue, "off")
    def test_cool(self):
        t = Thermostat(); t.cycle_mode(); t.cycle_mode()
        self.assertEqual(t.evaluate(75).led_blue, "pulse")
        self.assertEqual(t.evaluate(71).led_blue, "solid")
    def test_off(self):
        t = Thermostat()
        self.assertEqual((t.evaluate(70).led_red, t.evaluate(70).led_blue), ("off", "off"))
    def test_setpoint_limits(self):
        t = Thermostat(setpoint_f=90)
        self.assertEqual(t.adjust_setpoint(1), 90)
        self.assertEqual(t.adjust_setpoint(-1), 89)
    def test_invalid_sensor(self):
        with self.assertRaises(ValueError): Thermostat().evaluate(float("nan"))
    def test_conversion(self):
        self.assertAlmostEqual(celsius_to_fahrenheit(0), 32)
        self.assertAlmostEqual(celsius_to_fahrenheit(20), 68)

if __name__ == "__main__": unittest.main()
