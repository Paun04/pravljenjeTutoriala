from PMW3360_Odometry import PMW3360
import data
import threading
import time

sensor_l = PMW3360(
    name="L",
    spi_bus=0, spi_dev=0, cs_pin=data.l_sensor_pin, speed_hz=data.polling_interval_hz,
    min_squal=data.min_squal, max_delta_x=data.max_delta, max_delta_y=data.max_delta, min_delta_x=-data.max_delta, min_delta_y=-data.max_delta,
    invert_x=False, invert_y=False, cpi_default=data.cpi_default
)

sensor_r = PMW3360(
    name="R",
    spi_bus=0, spi_dev=0, cs_pin=data.r_sensor_pin, speed_hz=data.polling_interval_hz,
    min_squal=data.min_squal, max_delta_x=data.max_delta, max_delta_y=data.max_delta, min_delta_x=-data.max_delta, min_delta_y=-data.max_delta,
    invert_x=False, invert_y=False, cpi_default=data.cpi_default
)




spi_lock = threading.Lock()
stop_evt = threading.Event()

def get_optical_data():
    if (sensor_l is None) or (sensor_r is None):
        print("Optical sensors not initialized!")
        return
    try:
        while not stop_evt.is_set():
            with spi_lock:  # ensures exclusive SPI access if other code might use it
                data_a = sensor_l.read_burst(apply_filters=True, debug=False)
                data_b = sensor_r.read_burst(apply_filters=True, debug=False)
                sensor_l.get_all_data(data_a, data_b)

            # Example: throttle a bit; 1 kHz is very tight and will burn CPU
            # Adjust to your sensor timing needs (e.g., 100–500 Hz)
            print(f"SIMA Position: {data.sima_location:.2f}, Rotation: {data.sima_rotation:.2f}")
            time.sleep(0.005)
    except Exception as e:
        # don’t let the thread die silently
        print(f"[optical thread] error: {e}")


with spi_lock:
    data_a = sensor_l.read_burst(apply_filters=True, debug=False)
    data_b = sensor_r.read_burst(apply_filters=True, debug=False)
    sensor_l.get_all_data(data_a, data_b)

optical_odometry = threading.Thread(target=get_optical_data, daemon=True)

optical_odometry.start()