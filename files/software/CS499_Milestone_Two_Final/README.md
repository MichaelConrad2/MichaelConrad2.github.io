# CS 499 Milestone Two — Software Design and Engineering

## Contents
- `original/Thermostat.py`: unmodified CS 350 source provided by the student.
- `enhanced/thermostat.py`: hardware-independent control logic and validation.
- `enhanced/pi_adapter.py`: Raspberry Pi wiring adapter preserving original pins, UART, and LCD.
- `enhanced/test_thermostat.py`: automated unit tests.

## Run tests (no Raspberry Pi needed)
```sh
cd enhanced
python -m unittest -v
```

## Run on Raspberry Pi (hardware verification required)
Install the hardware libraries used in the original CS 350 project (`adafruit_ahtx0`, `adafruit_character_lcd`, `gpiozero`, `pyserial`, and dependencies); enable I2C and UART, check wiring, then run `python pi_adapter.py` in `enhanced`. This integration has not been tested on physical hardware.

## Architectural changes
The original program initialized hardware at import time and combined state, sensor access, outputs, and display in one class. The enhancement separates a pure thermostat domain model from Raspberry Pi I/O, validates setpoints and sensor readings, clamps button changes to 50–90°F, and turns off outputs on a sensor or output error. It retains the off/heat/cool mode cycle, 72°F default, LED indications, 16x2 display and 30-second UART telemetry.

## Scope
This is Milestone Two (software design/engineering), not the later circular-buffer/hysteresis or SQLite enhancements. Tests validate the pure core, not GPIO hardware. The safe-output behavior applies to LEDs, which simulate HVAC control; this is not a production safety certification.
