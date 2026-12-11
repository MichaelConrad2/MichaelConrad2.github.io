# CS 499 Milestone Three — Algorithms and Data Structures

Original artifact: CS 350 Raspberry Pi thermostat. `thermostat_original.py` is the provided baseline; `thermostat_enhanced.py` integrates `temperature_control.py`.

## Changes
- `deque(maxlen=5)` stores a bounded recent-temperature window; median filters isolated spikes.
- Hysteresis-based heat/cool demand reduces threshold oscillation.
- Set points are clamped to 50–90°F; nonfinite sensor data is rejected.
- Mode changes reset demand. Existing GPIO, LCD, and UART behavior remains in the enhanced integration.

## Tests
Run `python -m unittest -v test_temperature_control.py` from this folder. These tests require no Raspberry Pi hardware. The hardware integration has NOT been verified on a physical Pi; test there before claiming deployed functionality.

## Runtime
On Raspberry Pi, install the same hardware dependencies used by the original CS 350 project plus the local `temperature_control.py` module, then run `python thermostat_enhanced.py`. Do not run the hardware script on an ordinary desktop without GPIO and sensor hardware.

## Design notes
Filtering uses median over at most five samples (O(k log k) for the small window in the standard library implementation; O(k) memory). Set-point validation and hysteresis comparisons use O(1) time and space. The LCD and UART continue to report raw readings; control decisions use filtered readings. Hardware behavior remains to be tested.
