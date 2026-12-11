"""Raspberry Pi integration for the independently testable thermostat core.

Requires the original CS 350 hardware wiring and Python libraries. Not hardware verified.
"""
from datetime import datetime
from threading import Event, Lock
import logging

from thermostat import Thermostat, celsius_to_fahrenheit

LOG = logging.getLogger(__name__)

class PiThermostatApp:
    def __init__(self):
        # Defer Pi-only imports and hardware initialization until app startup.
        import board
        import digitalio
        import adafruit_ahtx0
        import adafruit_character_lcd.character_lcd as characterlcd
        import serial
        from gpiozero import Button, PWMLED

        self.stop = Event()
        self.lock = Lock()
        self.core = Thermostat()
        self.i2c = board.I2C()
        self.sensor = adafruit_ahtx0.AHTx0(self.i2c)
        self.red = PWMLED(18)
        self.blue = PWMLED(23)
        self.serial = serial.Serial('/dev/ttyS0', baudrate=115200, timeout=1)
        self.pins = [digitalio.DigitalInOut(pin) for pin in
                     (board.D17, board.D27, board.D5, board.D6, board.D13, board.D26)]
        self.lcd = characterlcd.Character_LCD_Mono(*self.pins, 16, 2)
        self.buttons = [Button(pin, pull_up=True, bounce_time=0.1) for pin in (24, 25, 12)]
        self.buttons[0].when_pressed = self.cycle_mode
        self.buttons[1].when_pressed = lambda: self.adjust(1)
        self.buttons[2].when_pressed = lambda: self.adjust(-1)

    def cycle_mode(self):
        with self.lock:
            self.core.cycle_mode()

    def adjust(self, delta):
        with self.lock:
            self.core.adjust_setpoint(delta)

    @staticmethod
    def set_led(led, action):
        led.off()
        if action == 'pulse':
            led.pulse(fade_in_time=1, fade_out_time=1, background=True)
        elif action == 'solid':
            led.on()

    def safe_outputs(self):
        self.red.off()
        self.blue.off()

    def run(self):
        ticks = 0
        while not self.stop.is_set():
            try:
                with self.lock:
                    temp = celsius_to_fahrenheit(self.sensor.temperature)
                    # Explicitly reject implausible readings; no output is energized on faults.
                    if not -40 <= temp <= 185:
                        raise ValueError('Temperature outside configured sensor range')
                    snapshot = self.core.evaluate(temp)
                    self.set_led(self.red, snapshot.led_red)
                    self.set_led(self.blue, snapshot.led_blue)
                line1 = datetime.now().strftime('%m/%d %H:%M:%S')
                line2 = (f'Temp: {temp:.1f} F' if ticks % 10 < 5
                         else f'{snapshot.mode.value} Set: {snapshot.setpoint_f:.0f} F')
                self.lcd.message = line1[:16].ljust(16) + '\n' + line2[:16].ljust(16)
                if ticks > 0 and ticks % 30 == 0:
                    message = f'{snapshot.mode.value.lower()},{temp:.1f},{snapshot.setpoint_f:.0f}\n'
                    self.serial.write(message.encode('utf-8'))
            except (ValueError, OSError, RuntimeError) as exc:
                LOG.error('Sensor/output fault; LEDs off: %s', exc)
                self.safe_outputs()
                try:
                    self.lcd.message = 'SENSOR FAULT    \nOUTPUTS OFF     '
                except (OSError, RuntimeError):
                    LOG.exception('Unable to display fault')
            ticks += 1
            self.stop.wait(1)

    def close(self):
        self.stop.set()
        self.safe_outputs()
        for button in self.buttons:
            button.close()
        self.red.close()
        self.blue.close()
        self.lcd.clear()
        for pin in self.pins:
            pin.deinit()
        self.serial.close()
        self.i2c.deinit()


def main():
    logging.basicConfig(level=logging.INFO)
    app = PiThermostatApp()
    try:
        app.run()
    except KeyboardInterrupt:
        pass
    finally:
        app.close()

if __name__ == '__main__':
    main()
