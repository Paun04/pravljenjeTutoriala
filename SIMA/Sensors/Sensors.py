# sensors.py
from Sensors.PMW3360_Odometry import PMW3360
import data
import threading
import time
import atexit

# ---------- Config ----------
DEBUG = data.sensor_debug   # for print debug
READ_DELAY_S = 0.005        # ~200 Hz odometry loop

# ---------- Module state ----------
_sensor_l = None
_sensor_r = None
_spi_lock = threading.Lock()
_stop_evt = threading.Event()
_thread   = None

# ---------- Lifecycle ----------
def _init_sensors():
    global _sensor_l, _sensor_r
    if _sensor_l is not None and _sensor_r is not None:
        return

    _sensor_l = PMW3360(
        name="L",
        spi_bus=0, spi_dev=0, cs_pin=data.l_sensor_pin, speed_hz=data.polling_interval_hz,
        min_squal=data.min_squal, max_delta_x=data.max_delta, max_delta_y=data.max_delta, min_delta_x=-data.max_delta, min_delta_y=-data.max_delta,
        invert_x=False, invert_y=False, cpi_default=data.cpi_default
    )

    _sensor_r = PMW3360(
        name="R",
        spi_bus=0, spi_dev=0, cs_pin=data.r_sensor_pin, speed_hz=data.polling_interval_hz,
        min_squal=data.min_squal, max_delta_x=data.max_delta, max_delta_y=data.max_delta, min_delta_x=-data.max_delta, min_delta_y=-data.max_delta,
        invert_x=False, invert_y=False, cpi_default=data.cpi_default
    )


def _prime_once():
    # Do one read to initialize internal state
    with _spi_lock:
        data_a = _sensor_l.read_burst(apply_filters=True, debug=False)
        data_b = _sensor_r.read_burst(apply_filters=True, debug=False)
        _sensor_l.get_all_data(data_a, data_b)

def _worker():
    try:
        while not _stop_evt.is_set():
            with _spi_lock:
                data_a = _sensor_l.read_burst(apply_filters=True, debug=False)
                data_b = _sensor_r.read_burst(apply_filters=True, debug=False)
                _sensor_l.get_all_data(data_a, data_b)
            #print("SENSORS WORKING")
            if DEBUG:
                try:
                    print(f"SIMA Position: {data.sima_location}, Rotation: {data.sima_rotation}")
                except Exception:
                    pass

            time.sleep(READ_DELAY_S)
    except Exception as e:
        # If shutting down, ignore; otherwise surface once
        if not _stop_evt.is_set():
            print(f"[sensors] worker error: {e}")

def start():
    """Initialize sensors (once) and start the background thread (once)."""
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop_evt.clear()
    _init_sensors()
    _prime_once()
    _thread = threading.Thread(target=_worker, name="optical_odometry", daemon=False)
    _thread.start()

def stop():
    """Signal the background thread to stop."""
    _stop_evt.set()

def join(timeout: float | None = 2.0):
    """Join the background thread."""
    global _thread
    if _thread:
        _thread.join(timeout)

def is_running() -> bool:
    return _thread is not None and _thread.is_alive()

def get_lock():
    """Optional: expose the SPI lock if other modules must do guarded SPI ops."""
    return _spi_lock

# Best-effort safety on interpreter exit
def _cleanup():
    try:
        stop()
    except Exception:
        pass
    try:
        join(1.0)
    except Exception:
        pass

atexit.register(_cleanup)
