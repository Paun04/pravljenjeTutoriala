import threading
import atexit  
from Movement.Stepper_Controller import Stepper_Driver
import data
import RPi.GPIO as GPIO 

M1_STEP, M1_DIR, M1_EN = 17, 27, 22   # Left motor
M2_STEP, M2_DIR, M2_EN = 5, 6, 12     # Right motor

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

print("Initializing drivers (BCM pinout)...")
m1 = Stepper_Driver(M1_STEP, M1_DIR, M1_EN, right_motor=False)  # left
m2 = Stepper_Driver(M2_STEP, M2_DIR, M2_EN, right_motor=True)   # right

print("Starting motor threads...")
start_workers(m1, m2)


# ----------------------------
# dodati ostale funkcije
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

