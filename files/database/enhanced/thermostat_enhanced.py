
"""CS 350 Module 7 Thermostat - Raspberry Pi 4B"""

from datetime import datetime
from threading import Event, Thread, Lock
from time import sleep

import board
import digitalio
import adafruit_ahtx0
import adafruit_character_lcd.character_lcd as characterlcd
import serial
from gpiozero import Button, PWMLED
from statemachine import State, StateMachine
from temperature_control import TemperatureController

DEBUG = True

# Initialize I2C temperature sensor
i2c = board.I2C()
sensor = adafruit_ahtx0.AHTx0(i2c)

# Initialize red and blue LEDs
red_led = PWMLED(18)
blue_led = PWMLED(23)

# Initialize UART
serial_port = serial.Serial(
    port='/dev/ttyS0',
    baudrate=115200,
    parity=serial.PARITY_NONE,
    stopbits=serial.STOPBITS_ONE,
    bytesize=serial.EIGHTBITS,
    timeout=1
)


class ManagedDisplay:
    def __init__(self):
        self.pins = [
            digitalio.DigitalInOut(pin)
            for pin in (
                board.D17, board.D27, board.D5,
                board.D6, board.D13, board.D26
            )
        ]
        self.lcd = characterlcd.Character_LCD_Mono(
            *self.pins, 16, 2
        )
        self.lcd.clear()

    def update(self, first, second):
        self.lcd.message = (
            first[:16].ljust(16)
            + '\n'
            + second[:16].ljust(16)
        )

    def close(self):
        self.lcd.clear()
        for pin in self.pins:
            pin.deinit()


class TemperatureMachine(StateMachine):

    off = State(initial=True)
    heat = State()
    cool = State()

    cycle = (
        off.to(heat)
        | heat.to(cool)
        | cool.to(off)
    )

    def __init__(self):
        self.setPoint = 72
        self.controller = TemperatureController(window=5, hysteresis=1.0)
        self.last_filtered = None
        self.lock = Lock()
        self.stop_event = Event()
        self.display_thread = None
        super().__init__()

    def on_enter_heat(self):
        self.updateLights()
        if DEBUG:
            print('Changing state to heat')

    def on_exit_heat(self):
        red_led.off()
        self.controller.reset()

    def on_enter_cool(self):
        self.updateLights()
        if DEBUG:
            print('Changing state to cool')

    def on_exit_cool(self):
        blue_led.off()
        self.controller.reset()

    def on_enter_off(self):
        red_led.off()
        blue_led.off()
        self.controller.reset()
        if DEBUG:
            print('Changing state to off')

    def processTempStateButton(self):
        with self.lock:
            self.cycle()

    def processTempIncButton(self):
        with self.lock:
            self.setPoint = self.controller.validate_setpoint(self.setPoint + 1)
            self.updateLights()
            if DEBUG:
                print('Set point:', self.setPoint)

    def processTempDecButton(self):
        with self.lock:
            self.setPoint = self.controller.validate_setpoint(self.setPoint - 1)
            self.updateLights()
            if DEBUG:
                print('Set point:', self.setPoint)

    def getFahrenheit(self):
        return sensor.temperature * 9.0 / 5.0 + 32.0

    def updateLights(self, current_temp=None):
        if current_temp is None:
            current_temp = self.getFahrenheit()
        # Filtering occurs once per new sensor sample in the display loop.
        # For button/state callbacks, reuse the latest filtered reading.
        filtered = self.last_filtered if self.last_filtered is not None else current_temp
        state = self.current_state.id
        active = self.controller.demand(state, filtered, self.setPoint)
        red_led.off()
        blue_led.off()
        if state == 'heat':
            if active:
                red_led.pulse(fade_in_time=1, fade_out_time=1, background=True)
            else:
                red_led.on()
        elif state == 'cool':
            if active:
                blue_led.pulse(fade_in_time=1, fade_out_time=1, background=True)
            else:
                blue_led.on()
        if DEBUG:
            print(f'State: {state}, filtered: {filtered:.1f} F, '
                  f'set point: {self.setPoint} F, demand: {active}')

    def setupSerialOutput(self, current_temp=None):
        if current_temp is None:
            current_temp = self.getFahrenheit()

        return (
            f'{self.current_state.id},'
            f'{current_temp:.1f},'
            f'{self.setPoint}\n'
        )

    def run(self):
        self.display_thread = Thread(
            target=self.manageMyDisplay,
            daemon=True
        )
        self.display_thread.start()

    def manageMyDisplay(self):
        display = None

        try:
            display = ManagedDisplay()
            ticks = 0

            while not self.stop_event.is_set():
                now = datetime.now()

                with self.lock:
                    temperature = self.getFahrenheit()
                    self.last_filtered = self.controller.add_reading(temperature)
                    state = self.current_state.id
                    set_point = self.setPoint

                    if ticks % 10 == 0:
                        self.updateLights(temperature)

                    if ticks > 0 and ticks % 30 == 0:
                        message = self.setupSerialOutput(
                            temperature
                        )
                        serial_port.write(
                            message.encode('utf-8')
                        )

                        if DEBUG:
                            print('UART:', message.strip())

                line1 = now.strftime('%m/%d %H:%M:%S')

                if ticks % 10 < 5:
                    line2 = f'Temp: {temperature:.1f} F'
                else:
                    line2 = f'{state.upper()} Set: {set_point} F'

                display.update(line1, line2)

                ticks += 1
                self.stop_event.wait(1)

        finally:
            if display is not None:
                display.close()

    def shutdown(self):
        self.stop_event.set()

        if self.display_thread is not None:
            self.display_thread.join(timeout=3)


def main():
    machine = None
    buttons = []

    try:
        machine = TemperatureMachine()

        mode_button = Button(
            24, pull_up=True, bounce_time=0.1
        )

        increase_button = Button(
            25, pull_up=True, bounce_time=0.1
        )

        decrease_button = Button(
            12, pull_up=True, bounce_time=0.1
        )

        buttons = [
            mode_button,
            increase_button,
            decrease_button
        ]

        mode_button.when_pressed = (
            machine.processTempStateButton
        )

        increase_button.when_pressed = (
            machine.processTempIncButton
        )

        decrease_button.when_pressed = (
            machine.processTempDecButton
        )

        machine.run()

        print(
            'Thermostat running. '
            'Press Ctrl+C to exit.'
        )

        while True:
            sleep(1)

    except KeyboardInterrupt:
        print('Stopping thermostat...')

    finally:
        if machine is not None:
            machine.shutdown()

        for button in buttons:
            button.close()

        red_led.off()
        blue_led.off()
        red_led.close()
        blue_led.close()

        serial_port.close()
        i2c.deinit()


if __name__ == '__main__':
    main()
