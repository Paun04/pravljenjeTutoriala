import time
import RPi.GPIO as GPIO
from typing import Optional

class Stepper_Driver:
    def __init__(
        self,
        step_pin: int,
        dir_pin: int,
        enable_pin: int,
        microstep: int = 16,
        steps_per_rev: int = 200,
        *,
        enabled_on_init: bool = True,        
        en_active_low: bool = True           
    ):
        self.step_pin = step_pin
        self.dir_pin = dir_pin
        self.en_pin = enable_pin
        self.microsteps = max(1, int(microstep))
        self.steps_per_rev = int(steps_per_rev)
        self.en_active_low = en_active_low

        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.step_pin, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(self.dir_pin,  GPIO.OUT, initial=GPIO.LOW)

        # Set EN to disabled by default
        GPIO.setup(self.en_pin,   GPIO.OUT,
                   initial=(GPIO.HIGH if self.en_active_low else GPIO.LOW))

        if enabled_on_init:
            self.set_enable_state(True)  # enable now

    # ---------- enable/dir ----------
    def set_enable_state(self, new_enable: bool):
        """True = enabled, False = disabled."""
        if self.en_active_low:
            GPIO.output(self.en_pin, GPIO.LOW if new_enable else GPIO.HIGH)
        else:
            GPIO.output(self.en_pin, GPIO.HIGH if new_enable else GPIO.LOW)

    def set_direction(self, new_direction: bool):
        """True=CW (DIR=1), False=CCW (DIR=0)."""
        GPIO.output(self.dir_pin, GPIO.HIGH if new_direction else GPIO.LOW)

    # ---------- timing ----------
    def _rpm_to_period_s(self, rpm: float, microsteps_per_rev: int) -> float:
        steps_per_sec = max(1.0, (rpm * microsteps_per_rev) / 60.0)
        return 1.0 / steps_per_sec

    def _pulse(self, period: float):
        GPIO.output(self.step_pin, GPIO.HIGH)
        time.sleep(period * 0.5)
        GPIO.output(self.step_pin, GPIO.LOW)
        time.sleep(period * 0.5)

    # ---------- motion ----------
    def move_steps(
        self,
        steps: int,
        rpm: float = 60.0,
        direction: bool = True,
        accel_rpm: Optional[float] = None,
        decel_rpm: Optional[float] = None
    ):
        if steps <= 0:
            return

        self.set_direction(direction)
        microsteps_per_rev = self.steps_per_rev * self.microsteps
        base_period = self._rpm_to_period_s(rpm, microsteps_per_rev)

        if (accel_rpm or decel_rpm) and rpm > 0:
            accel_rpm = accel_rpm or rpm
            decel_rpm = decel_rpm or rpm

            accel_steps = min(steps // 4, max(1, int((accel_rpm / rpm) * steps // 4)))
            decel_steps = min(steps // 4, max(1, int((decel_rpm / rpm) * steps // 4)))
            cruise_steps = max(0, steps - accel_steps - decel_steps)

            for i in range(1, accel_steps + 1):
                r = max(1e-3, rpm * (i / accel_steps))
                self._pulse(self._rpm_to_period_s(r, microsteps_per_rev))

            for _ in range(cruise_steps):
                self._pulse(base_period)

            for i in range(decel_steps, 0, -1):
                r = max(1e-3, rpm * (i / decel_steps))
                self._pulse(self._rpm_to_period_s(r, microsteps_per_rev))
        else:
            for _ in range(steps):
                self._pulse(base_period)

    def move_revs(
        self,
        revs: float,
        rpm: float = 60.0,
        direction: bool = True,
        accel_rpm: Optional[float] = None,
        decel_rpm: Optional[float] = None
    ):
        total_microsteps = int(round(abs(revs) * self.steps_per_rev * self.microsteps))
        self.move_steps(
            total_microsteps,
            rpm=rpm,
            direction=(direction if revs >= 0 else not direction),
            accel_rpm=accel_rpm,
            decel_rpm=decel_rpm
        )

    def cleanup(self, disable: bool = True):
        try:
            if disable:
                self.set_enable_state(False)
        finally:
            pass

# ---------- Example ----------
if __name__ == "__main__":
    M1_STEP, M1_DIR, M1_EN = 17, 27, 22
    M2_STEP, M2_DIR, M2_EN = 5, 6, 12

    try:
        m1 = Stepper_Driver(M1_STEP, M1_DIR, M1_EN, microstep=16, steps_per_rev=200, enabled_on_init=True)
        m2 = Stepper_Driver(M2_STEP, M2_DIR, M2_EN, microstep=16, steps_per_rev=200, enabled_on_init=True)

        print("Motor 1: Half revolution CW at 60 rpm")
        m1.move_revs(0.5, rpm=60, direction=True)

        print("Motor 2: Half revolution CCW at 30 rpm with accel/decel")
        m2.move_revs(-0.5, rpm=30, accel_rpm=15, decel_rpm=15)

        for _ in range(4):
            m1.move_revs(0.1, rpm=90)
            m2.move_revs(0.1, rpm=90)

    except KeyboardInterrupt:
        pass
    finally:
        m1.cleanup()
        m2.cleanup()
        # Optionally: GPIO.cleanup()  # if this is the only script using GPIO
