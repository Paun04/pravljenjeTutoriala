import time
import RPi.GPIO as GPIO
import data

# ----------------------------
# Config (BCM pin numbering)
# ----------------------------
M1_STEP, M1_DIR, M1_EN = 17, 27, 22   # Left motor
M2_STEP, M2_DIR, M2_EN = 5, 6, 12     # Right motor

# Map 0–100% -> steps per second (tune for your mechanics/driver)
MIN_SPS = 0.0
MAX_SPS = 1000.0    # 1000 steps/sec @ 100%

# Optional: enforce a minimal pulse width (seconds). For A4988/DRV8825 ~1–2 µs min.
MIN_HIGH_TIME = 2e-6
MIN_LOW_TIME  = 2e-6




class Stepper_Driver:
    def __init__(self, step_pin, dir_pin, enable_pin, *, en_active_low=True, right_motor=False):
        self.step_pin = step_pin
        self.dir_pin  = dir_pin
        self.en_pin   = enable_pin
        self.en_active_low = en_active_low
        self.right_motor = right_motor

        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)

        GPIO.setup(self.step_pin, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(self.dir_pin,  GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(self.en_pin,   GPIO.OUT,
                   initial=(GPIO.HIGH if self.en_active_low else GPIO.LOW))

        # default direction (CW=True)
        self.set_direction(True)

    def set_enable_state(self, enable: bool):
        if self.en_active_low:
            GPIO.output(self.en_pin, GPIO.LOW if enable else GPIO.HIGH)
        else:
            GPIO.output(self.en_pin, GPIO.HIGH if enable else GPIO.LOW)

    def set_direction(self, clockwise: bool):
        GPIO.output(self.dir_pin, GPIO.HIGH if clockwise else GPIO.LOW)

    def _pct_to_sps(self, pct: float) -> float:
        pct = max(0.0, min(100.0, float(pct)))
        return MIN_SPS + (MAX_SPS - MIN_SPS) * (pct / 100.0)

    def pulse(self):
        """
        One step pulse based on current speed % (reads from global 'data').
        If speed is 0, it idles briefly.
        """
        pct = data.right_motor_speed_pid if self.right_motor else data.left_motor_speed_pid
        sps = self._pct_to_sps(pct)

        if sps <= 0.0:
            # idle: yield a bit so we don't burn CPU
            time.sleep(0.002)
            return

        period = 1.0 / sps
        half = period * 0.5

        # respect minimal pulse widths
        high_t = max(half, MIN_HIGH_TIME)
        low_t  = max(half, MIN_LOW_TIME)

        GPIO.output(self.step_pin, GPIO.HIGH); time.sleep(high_t)
        GPIO.output(self.step_pin, GPIO.LOW);  time.sleep(low_t)

