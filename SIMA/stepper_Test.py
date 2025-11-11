# file: tmc2209_test.py
import RPi.GPIO as GPIO
import time

# --- PIN SETUP STEPPER 1 (BCM numbering) ---
STEP1 = 17   # Step signal
DIR1  = 27   # Direction
EN1   = 22   # Enable (active LOW)

# --- PIN SETUP STEPPER 1 (BCM numbering) ---
STEP2 = 5   # Step signal
DIR2  = 6   # Direction
EN2   = 12   # Enable (active LOW)


# --- MOTOR SETTINGS ---
MICROSTEPS = 16      # match your board's jumper/solder configuration
STEPS_PER_REV = 200  # most 1.8° motors
RPM = 40            # rotation speed

# --- INITIALIZE GPIO ---
GPIO.setmode(GPIO.BCM)
GPIO.setup(STEP1, GPIO.OUT)
GPIO.setup(DIR1, GPIO.OUT)
GPIO.setup(EN1, GPIO.OUT)

GPIO.setup(STEP2, GPIO.OUT)
GPIO.setup(DIR2, GPIO.OUT)
GPIO.setup(EN2, GPIO.OUT)

# Enable driver (active LOW)
GPIO.output(EN1, GPIO.LOW)
GPIO.output(EN2, GPIO.LOW)


# Calculate step timing
microsteps_per_rev = STEPS_PER_REV * MICROSTEPS
steps_per_sec = (RPM * microsteps_per_rev) / 60.0
period = 1.0 / steps_per_sec
half_period = period / 2.0

def test():
    try:
    # --- TURN BOTH MOTORS CW ---
        print("Turning both motors CW 1 revolution...")
        GPIO.output(DIR1, GPIO.HIGH)
        GPIO.output(DIR2, GPIO.LOW)

        for _ in range(microsteps_per_rev * 2):
            GPIO.output(STEP1, GPIO.HIGH)
            GPIO.output(STEP2, GPIO.HIGH)
            time.sleep(half_period)
            GPIO.output(STEP1, GPIO.LOW)
            GPIO.output(STEP2, GPIO.LOW)
            time.sleep(half_period)

        time.sleep(1)

        # --- TURN BOTH MOTORS CCW ---
        print("Turning both motors CCW 1 revolution...")
        GPIO.output(DIR1, GPIO.LOW)
        GPIO.output(DIR2, GPIO.HIGH)

        for _ in range(microsteps_per_rev * 2):
            GPIO.output(STEP1, GPIO.HIGH)
            GPIO.output(STEP2, GPIO.HIGH)
            time.sleep(half_period)
            GPIO.output(STEP1, GPIO.LOW)
            GPIO.output(STEP2, GPIO.LOW)
            time.sleep(half_period)

    finally:
        print("Zatvaram")
        # Disable both drivers (to reduce heat)
        # GPIO.output(EN1, GPIO.HIGH)
        # GPIO.output(EN2, GPIO.HIGH)
        # GPIO.cleanup()
        # print("Test finished, GPIO cleaned up.")
