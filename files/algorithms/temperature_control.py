"""Pure-Python thermostat algorithms; independent of Raspberry Pi hardware."""
from collections import deque
from math import isfinite
from statistics import median

class TemperatureController:
    """Bounded rolling-median filter and hysteresis-based demand controller."""
    def __init__(self, window=5, hysteresis=1.0, minimum=50, maximum=90):
        if not isinstance(window, int) or isinstance(window, bool) or window < 1:
            raise ValueError("window must be a positive integer")
        if not isfinite(hysteresis) or hysteresis <= 0:
            raise ValueError("hysteresis must be positive and finite")
        if minimum >= maximum:
            raise ValueError("invalid set-point range")
        self.samples = deque(maxlen=window)
        self.hysteresis = float(hysteresis)
        self.minimum, self.maximum = minimum, maximum
        self.active = False

    def add_reading(self, temperature):
        if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not isfinite(temperature):
            raise ValueError("temperature must be finite numeric data")
        self.samples.append(float(temperature))
        return median(self.samples)

    def validate_setpoint(self, value):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
            raise ValueError("set point must be finite numeric data")
        return max(self.minimum, min(self.maximum, value))

    def demand(self, mode, temperature, setpoint):
        """Heat engages below setpoint-band, disengages at setpoint;
        cool engages above setpoint+band, disengages at setpoint.
        Between thresholds, preserve previous demand to avoid rapid toggling.
        """
        setpoint = self.validate_setpoint(setpoint)
        if mode not in ('off', 'heat', 'cool'):
            raise ValueError("unsupported mode")
        if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) or not isfinite(temperature):
            raise ValueError("temperature must be finite numeric data")
        if mode == 'off':
            self.active = False
        elif mode == 'heat':
            if temperature <= setpoint - self.hysteresis:
                self.active = True
            elif temperature >= setpoint:
                self.active = False
        else:
            if temperature >= setpoint + self.hysteresis:
                self.active = True
            elif temperature <= setpoint:
                self.active = False
        return self.active

    def reset(self):
        self.active = False
