"""Hardware-independent thermostat domain logic for CS 499 enhancement one."""
from dataclasses import dataclass
from enum import Enum
from math import isfinite

class Mode(str, Enum):
    OFF = "OFF"
    HEAT = "HEAT"
    COOL = "COOL"

@dataclass(frozen=True)
class Snapshot:
    mode: Mode
    temperature_f: float
    setpoint_f: float
    led_red: str
    led_blue: str

class Thermostat:
    """Pure application logic; a GPIO adapter can call these methods."""
    def __init__(self, setpoint_f: float = 72.0, min_f: float = 50.0, max_f: float = 90.0):
        if not all(isfinite(x) for x in (setpoint_f, min_f, max_f)):
            raise ValueError("Setpoint and bounds must be finite")
        if min_f >= max_f or not min_f <= setpoint_f <= max_f:
            raise ValueError("Invalid setpoint bounds")
        self.min_f, self.max_f = min_f, max_f
        self.setpoint_f = float(setpoint_f)
        self.mode = Mode.OFF

    def cycle_mode(self) -> Mode:
        self.mode = {Mode.OFF: Mode.HEAT, Mode.HEAT: Mode.COOL, Mode.COOL: Mode.OFF}[self.mode]
        return self.mode

    def adjust_setpoint(self, delta: int) -> float:
        if delta not in (-1, 1):
            raise ValueError("Button adjustment must be +1 or -1 degree")
        self.setpoint_f = min(self.max_f, max(self.min_f, self.setpoint_f + delta))
        return self.setpoint_f

    def evaluate(self, temperature_f: float) -> Snapshot:
        if not isinstance(temperature_f, (int, float)) or not isfinite(temperature_f):
            raise ValueError("Temperature must be a finite number")
        red, blue = "off", "off"
        if self.mode == Mode.HEAT:
            red = "pulse" if temperature_f < self.setpoint_f else "solid"
        elif self.mode == Mode.COOL:
            blue = "pulse" if temperature_f > self.setpoint_f else "solid"
        return Snapshot(self.mode, float(temperature_f), self.setpoint_f, red, blue)

def celsius_to_fahrenheit(celsius: float) -> float:
    if not isinstance(celsius, (int, float)) or not isfinite(celsius):
        raise ValueError("Invalid Celsius reading")
    return celsius * 9 / 5 + 32
