#   Opticki
#       SPI - MOSI 10, MISO 9, SCKL 11, CS1 24, CS2 25
#    
#   Stepperi 
#       M1_STEP, M1_DIR, M1_EN = 17, 27, 22
#       M2_STEP, M2_DIR, M2_EN = 5, 6, 12
#
#   Enkoderi
#       I2C1 - SDA 2, SCL 3, DIR 4 - ljubicast, bela, narandzasta DESNI
#       I2C2 - SDA 0, SCL 1, DIR 26 - LJUBICASTA, BELA, zuta LEVI
#
import data
import Sensors.Sensors as sensors
import RPi.GPIO as GPIO
import time
import threading
import Movement.moving as moving
#from SIMA.Logging.odometry_logger import OdometryLogger
from Logging.odometry_logger import OdometryLogger
#


logger = OdometryLogger("logs/odometry_log2.csv")


spi_lock = threading.Lock()
stop_evt = threading.Event()



def main():


    GPIO.setmode(GPIO.BCM)
    print("UKLJUCUJEM GPIO...")

    sensors.start()

    try:   
        while True:   
            # Idle
            moving.change_speed(0);     time.sleep(1.0)

            # Slow forward-ish
            moving.change_speed(10);    time.sleep(2.0)

            # Medium
            moving.change_speed(50);    time.sleep(2.0)

            # Fast
            moving.change_speed(100);   time.sleep(2.0)

            # Rotation examples (L slow / R fast, then swap)
            moving.change_rotation_speed(20, 80); time.sleep(2.0)
            moving.change_rotation_speed(80, 20); time.sleep(2.0)

            # Back to medium
            moving.change_speed(40);    time.sleep(2.0)

    except KeyboardInterrupt:
        print("\nCtrl+C received. Shutting down...")
    finally:
        # 1) Stop/Join the sensors thread FIRST (so it stops touching SPI)
        try:
            sensors.stop()
            sensors.join(timeout=2.0)
        except Exception as e:
            print(f"sensors.stop/join error: {e}")

        # 2) Stop motor pulsing threads (so they stop touching GPIO)
        try:
            moving.stop_workers()
        except Exception as e:
            print(f"moving.stop_workers() error: {e}")

        # 3) Close logger
        try:
            logger.close()
        except Exception:
            pass

        # 4) Finally clean up GPIO
        try:
            GPIO.cleanup()
        except Exception as e:
            print(f"GPIO.cleanup() error: {e}")

        print("Shutdown complete.")

if __name__ == "__main__":
    main()





