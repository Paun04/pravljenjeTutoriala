#!/usr/bin/env python3
# Standalone threaded stepper pulser for two NEMA17 motors on Raspberry Pi (BCM pins)
# - One background thread per motor calling pulse()
# - Change speeds live from main()
# - Clean shutdown on Ctrl+C

import time
import threading
import atexit
import RPi.GPIO as GPIO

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

# ----------------------------
# Shared data (like your data.py)
# ----------------------------
class Data:
    left_motor_speed_pid  = 0.0  # 0..100 %
    right_motor_speed_pid = 0.0  # 0..100 %

data = Data()

# ----------------------------
# Simple stepper driver
# ----------------------------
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

# ----------------------------
# Threaded workers
# ----------------------------
_stop_evt = threading.Event()
_threads = []

def _pulse_worker(motor: Stepper_Driver, name: str):
    try:
        motor.set_enable_state(True)
        while not _stop_evt.is_set():
            motor.pulse()
        # on stop, disable
        motor.set_enable_state(False)
    except Exception as e:
        # If this happens not during shutdown, print it
        if not _stop_evt.is_set():
            print(f"[{name}] worker error: {e}")

def start_workers(m1: Stepper_Driver, m2: Stepper_Driver):
    global _threads
    if _threads:
        return
    t1 = threading.Thread(target=_pulse_worker, args=(m1, "left"), daemon=True)
    t2 = threading.Thread(target=_pulse_worker, args=(m2, "right"), daemon=True)
    t1.start(); t2.start()
    _threads = [t1, t2]

def stop_workers():
    _stop_evt.set()
    for t in _threads:
        t.join(timeout=2.0)

def _cleanup():
    """Registered via atexit, but main() also calls stop/cleanup explicitly."""
    try:
        stop_workers()
    except Exception:
        pass
    try:
        GPIO.cleanup()
    except Exception:
        pass

atexit.register(_cleanup)

# ----------------------------
# Convenience API (like moving.py)
# ----------------------------
def change_speed(percent: float):
    """Set both motors to the same speed percent (0..100)."""
    data.left_motor_speed_pid = float(percent)
    data.right_motor_speed_pid = float(percent)
    print(f"[speed] both = {percent:.1f}%")

def change_rotation_speed(percent_left: float, percent_right: float):
    """Set different speeds for left/right (0..100)."""
    data.left_motor_speed_pid = float(percent_left)
    data.right_motor_speed_pid = float(percent_right)
    print(f"[speed] left={percent_left:.1f}%  right={percent_right:.1f}%")

# ----------------------------
# Demo main
# ----------------------------
def main():
    print("Initializing drivers (BCM pinout)...")
    m1 = Stepper_Driver(M1_STEP, M1_DIR, M1_EN, right_motor=False)  # left
    m2 = Stepper_Driver(M2_STEP, M2_DIR, M2_EN, right_motor=True)   # right

    print("Starting motor threads...")
    start_workers(m1, m2)

    print("Demo sequence. Press Ctrl+C to stop.")
    try:
        # Idle
        change_speed(0);         time.sleep(1.5)

        # Slow
        change_speed(10);        time.sleep(2.0)

        # Medium
        change_speed(50);        time.sleep(2.0)

        # Fast
        change_speed(100);       time.sleep(2.0)

        # Spin in place-ish (example: left slow, right fast)
        change_rotation_speed(20, 80); time.sleep(2.0)
        change_rotation_speed(80, 20); time.sleep(2.0)

        # Back to medium
        change_speed(40);        time.sleep(2.0)

        print("Holding… Ctrl+C to exit.")
        while True:
            time.sleep(0.25)

    except KeyboardInterrupt:
        print("\nCtrl+C received, shutting down...")
    finally:
        # stop threads first, then cleanup GPIO
        stop_workers()
        GPIO.cleanup()
        print("Shutdown complete.")

if __name__ == "__main__":
    main()
