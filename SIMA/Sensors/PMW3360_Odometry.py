import spidev
import RPi.GPIO as GPIO
import time
import math
import data

# =============================================================================
# PMW3360 REGISTERS
# =============================================================================
REG_PRODUCT_ID = 0x00
REG_REVISION_ID = 0x01
REG_MOTION = 0x02
REG_DELTA_X_L = 0x03
REG_DELTA_X_H = 0x04
REG_DELTA_Y_L = 0x05
REG_DELTA_Y_H = 0x06
REG_SQUAL = 0x07
REG_CONFIG1 = 0x0F
REG_POWER_UP_RESET = 0x3A
REG_INVERSE_PRODUCT_ID = 0x3F
REG_MOTION_BURST = 0x50

# =============================================================================
# FILTER PARAMS (TUNE AS NEEDED)
# =============================================================================
MIN_SQUAL = 15
MAX_DELTA_X = 127
MAX_DELTA_Y = 127
MIN_DELTA_X = -127
MIN_DELTA_Y = -127

DISTANCE_BETWEEN_SENSORS_MM = 50.0  # mm
DISTANCE_TO_ORBIT_MM = 55.6  # mm

# ORIENTATION
INVERT_X = False
INVERT_Y = False

MM_PER_INCH = 25.4  # constant

# =============================================================================
# PMW3360 CLASS
# =============================================================================
class PMW3360:
    def __init__(self, name="sensor", spi_bus=0, spi_dev=0, cs_pin=25, speed_hz=2_000_000,
                 min_squal=MIN_SQUAL, max_delta_x=MAX_DELTA_X, max_delta_y=MAX_DELTA_Y,
                 min_delta_x=MIN_DELTA_X, min_delta_y=MIN_DELTA_Y,
                 invert_x=INVERT_X, invert_y=INVERT_Y, cpi_default=1600):
        """Initialize PMW3360 sensor instance."""
        self.name = name
        self.cs_pin = cs_pin
        self.spi_speed = speed_hz
        self.spi = None

        # Filter params
        self.min_squal = min_squal
        self.max_delta_x = max_delta_x
        self.max_delta_y = max_delta_y
        self.min_delta_x = min_delta_x
        self.min_delta_y = min_delta_y

        # Orientation
        self.invert_x = invert_x
        self.invert_y = invert_y

        # Stats
        self.filtered_count = 0
        self.total_reads = 0

        # Metrics
        self.cpi = None
        self.counts_to_mm = None  # set in set_cpi

        # --- GPIO/SPI setup ---
        # Important: DO NOT call GPIO.cleanup() here, multiple instances share GPIO.
        GPIO.setmode(GPIO.BCM)

        # SPI
        self.spi = spidev.SpiDev()
        self.spi.open(spi_bus, spi_dev)
        self.spi.max_speed_hz = speed_hz
        self.spi.mode = 0b11
        self.spi.no_cs = True  # manual CS with GPIO

        # CS pin
        GPIO.setup(self.cs_pin, GPIO.OUT, initial=GPIO.HIGH)

        # Initialize sensor
        self.initialize(cpi_default=cpi_default)

        

    def _write_register(self, address, value):
        GPIO.output(self.cs_pin, GPIO.LOW)
        time.sleep(0.000001)
        self.spi.xfer2([address | 0x80, value])
        time.sleep(0.000020)
        GPIO.output(self.cs_pin, GPIO.HIGH)
        time.sleep(0.000100)

    def _read_register(self, address):
        GPIO.output(self.cs_pin, GPIO.LOW)
        time.sleep(0.000001)
        self.spi.xfer2([address & 0x7F])
        time.sleep(0.000160)
        value = self.spi.xfer2([0x00])[0]
        time.sleep(0.000001)
        GPIO.output(self.cs_pin, GPIO.HIGH)
        time.sleep(0.000100)
        return value

    def _convert_to_signed_16bit(self, value):
        if value & 0x8000:
            return value - 0x10000
        return value
    
    def to_signed16(h, l):
        val = (h << 8) | l
        return val - 0x10000 if (val & 0x8000) else val

    def initialize(self, cpi_default=1600):
        print(f"[{self.name}] Initializing PMW3360...")

        # Power-up reset (CS wiggle per datasheet timing)
        GPIO.output(self.cs_pin, GPIO.HIGH)
        time.sleep(0.001)
        GPIO.output(self.cs_pin, GPIO.LOW)
        time.sleep(0.001)
        GPIO.output(self.cs_pin, GPIO.HIGH)
        time.sleep(0.050)

        # Read IDs
        product_id = self._read_register(REG_PRODUCT_ID)
        revision_id = self._read_register(REG_REVISION_ID)
        inverse_product_id = self._read_register(REG_INVERSE_PRODUCT_ID)

        print(f"[{self.name}] Product ID: 0x{product_id:02X} (Expected: 0x42)")
        print(f"[{self.name}] Revision ID: 0x{revision_id:02X}")
        print(f"[{self.name}] Inverse Product ID: 0x{inverse_product_id:02X}")

        if product_id != 0x42:
            raise Exception(f"[{self.name}] Wrong Product ID: 0x{product_id:02X}")

        # Power up reset reg
        self._write_register(REG_POWER_UP_RESET, 0x5A)
        time.sleep(0.050)

        # Clear registers
        self._read_register(REG_MOTION)
        self._read_register(REG_DELTA_X_L)
        self._read_register(REG_DELTA_X_H)
        self._read_register(REG_DELTA_Y_L)
        self._read_register(REG_DELTA_Y_H)

        # Set CPI
        self.set_cpi(cpi_default)

        # Show filter params
        print(f"[{self.name}] Filters:")
        print(f"  Min SQUAL: {self.min_squal}")
        print(f"  ΔX range: {self.min_delta_x} .. {self.max_delta_x} counts")
        print(f"  ΔY range: {self.min_delta_y} .. {self.max_delta_y} counts")
        print(f"  Invert X: {self.invert_x}")
        print(f"  Invert Y: {self.invert_y}")
        print(f"  Scale: 1 count = {self.counts_to_mm:.6f} mm @ CPI={self.cpi}")
        print(f"[{self.name}] Initialization done.\n")

    def set_cpi(self, cpi):
        cpi = max(100, min(12000, cpi))
        cpi_value = (cpi // 100) - 1
        self._write_register(REG_CONFIG1, cpi_value)
        time.sleep(0.001)
        self.cpi = (cpi_value + 1) * 100
        self.counts_to_mm = MM_PER_INCH / self.cpi
        print(f"[{self.name}] CPI set to: {self.cpi} (1 count = {self.counts_to_mm:.6f} mm)")

    def set_orientation(self, invert_x=None, invert_y=None):
        if invert_x is not None:
            self.invert_x = invert_x
        if invert_y is not None:
            self.invert_y = invert_y
        print(f"[{self.name}] Orientation: Invert X={self.invert_x}, Invert Y={self.invert_y}")

    def set_filter_params(self, min_squal=None, max_delta_x=None, max_delta_y=None,
                          min_delta_x=None, min_delta_y=None):
        if min_squal is not None:
            self.min_squal = min_squal
        if max_delta_x is not None:
            self.max_delta_x = max_delta_x
        if max_delta_y is not None:
            self.max_delta_y = max_delta_y
        if min_delta_x is not None:
            self.min_delta_x = min_delta_x
        if min_delta_y is not None:
            self.min_delta_y = min_delta_y

        print(f"[{self.name}] New filter params:")
        print(f"  Min SQUAL: {self.min_squal}")
        print(f"  ΔX range: {self.min_delta_x} .. {self.max_delta_x} counts")
        print(f"  ΔY range: {self.min_delta_y} .. {self.max_delta_y} counts")

    def _apply_filters(self, dx, dy, motion_bit, squal):
        self.total_reads += 1

        if not motion_bit:
            self.filtered_count += 1
            return 0, 0, False

        if squal < self.min_squal:
            self.filtered_count += 1
            return 0, 0, False

        if dx > self.max_delta_x:
            dx = self.max_delta_x
        elif dx < self.min_delta_x:
            dx = self.min_delta_x

        if dy > self.max_delta_y:
            dy = self.max_delta_y
        elif dy < self.min_delta_y:
            dy = self.min_delta_y

        return dx, dy, True


    def read_burst(self, apply_filters=True, debug=False):
        GPIO.output(self.cs_pin, GPIO.LOW)
        time.sleep(0.000001)
        self.spi.xfer2([REG_MOTION_BURST & 0x7F])
        time.sleep(0.000035)
        data = self.spi.xfer2([0] * 12)
        GPIO.output(self.cs_pin, GPIO.HIGH)
        time.sleep(0.000001)

        motion = data[0]
        dx_l = data[2]
        dx_h = data[3]
        dy_l = data[4]
        dy_h = data[5]
        squal = data[6]

        # if debug:
        #     print(f"[{self.name}] Raw: DX_L=0x{dx_l:02X}, DX_H=0x{dx_h:02X}, DY_L=0x{dy_l:02X}, DY_H=0x{dy_h:02X}")

        dx_combined = (dx_h << 8) | dx_l
        dy_combined = (dy_h << 8) | dy_l

        dx = self._convert_to_signed_16bit(dx_combined)
        dy = self._convert_to_signed_16bit(dy_combined)


        if self.invert_x:
            dx = -dx
        if self.invert_y:
            dy = -dy

        dx_raw = dx
        dy_raw = dy

        is_valid = True
        if apply_filters:
            dx, dy, is_valid = self._apply_filters(dx, dy, (motion & 0x80) != 0, squal)

        dx_mm = dx * self.counts_to_mm
        dy_mm = dy * self.counts_to_mm
        dx_raw_mm = dx_raw * self.counts_to_mm
        dy_raw_mm = dy_raw * self.counts_to_mm

        return {
            'motion': (motion & 0x80) != 0,
            'dx': dx,
            'dy': dy,
            'dx_raw': dx_raw,
            'dy_raw': dy_raw,
            'dx_mm': dx_mm,
            'dy_mm': dy_mm,
            'dx_raw_mm': dx_raw_mm,
            'dy_raw_mm': dy_raw_mm,
            'squal': squal,
            'filtered': not is_valid
        }


    def get_filter_stats(self):
        if self.total_reads == 0:
            return 0.0
        return (self.filtered_count / self.total_reads) * 100.0

    def reset_filter_stats(self):
        self.filtered_count = 0
        self.total_reads = 0

    # NASLI SMO JAKO DOBRO RESENJE I ONDA MI NE TREBA OVO  
    def get_offset_sensor_locations(self, sensor_location, right_vector_normalized):
        sensor_offset_location = sensor_location
        sensor_offset_location = sensor_offset_location[0] + (right_vector_normalized[0] * DISTANCE_TO_ORBIT_MM), sensor_offset_location[1] + (right_vector_normalized[1] * DISTANCE_TO_ORBIT_MM) 
        return sensor_offset_location
        

    def get_normalized_right_vector_left_sensor(self, data_r, data_l):

        right_vector_left_sensor = data_l[1]-data_r[1], data_r[0]-data_l[0]

        right_vector_left_sensor_length = math.sqrt( right_vector_left_sensor[0]**2 + right_vector_left_sensor[1]**2 )

        if(right_vector_left_sensor_length == 0):
            return 0.0, 0.0

        right_vector_left_sensor_normalized = right_vector_left_sensor[0]/right_vector_left_sensor_length, right_vector_left_sensor[1]/right_vector_left_sensor_length

        return right_vector_left_sensor_normalized
    
    def get_rotation_from_points(self, point_a, point_b):
        dx = point_b[0] - point_a[0]
        dy = point_b[1] - point_a[1]
        print("="*20)
        print(f"DX: {dx}, DY: {dy}")
        angle = math.atan2(dy, dx)
        print(f"ANGLE DEG: {math.degrees(angle)}")
        print("="*20)
        return math.degrees(angle)
    
    def get_all_data(self, sensor_data_l, sensor_data_r):

        # --- Pomeraji senzora (lokalni okvir robota) ---
        # Dodajemo minus da se ispravi smer kretanja
        dx_l = -sensor_data_l['dx_mm']
        dy_l = -sensor_data_l['dy_mm']
        dx_r = -sensor_data_r['dx_mm']
        dy_r = -sensor_data_r['dy_mm']

        # --- Ažuriranje pojedinačnih pozicija senzora ---
        data.sima_location_l[0] += dx_l
        data.sima_location_l[1] += dy_l
        data.sima_location_r[0] += dx_r
        data.sima_location_r[1] += dy_r

        # --- Rotacija robota (Δθ) ---
        delta_theta = (dy_r - dy_l) / DISTANCE_BETWEEN_SENSORS_MM  # radijani
        delta_theta_deg = math.degrees(delta_theta)

        # --- Translacija robota (centar između senzora) ---
        dx_center = (dx_l + dx_r) / 2.0
        dy_center = (dy_l + dy_r) / 2.0

        # --- Pretvaranje u globalni koordinatni sistem ---
        theta_rad = math.radians(data.sima_rotation)
        cos_t = math.cos(theta_rad)
        sin_t = math.sin(theta_rad)

        global_dx = dx_center * cos_t - dy_center * sin_t
        global_dy = dx_center * sin_t + dy_center * cos_t

        data.sima_location[0] += global_dx
        data.sima_location[1] += global_dy
        data.sima_rotation += delta_theta_deg

        







        

    def get_vector_length(self, vector):
        return math.sqrt(vector[0]**2 + vector[1]**2)
    
    def get_dot_product(self, vector_a, vector_b):
        return vector_a[0]*vector_b[0] + vector_a[1]*vector_b[1]

    def wrap_to_pi(self, a):
        return (a + math.pi) % (2*math.pi) - math.pi
    
    def calculate_robot_rotation(self, dx_l, dy_l, dx_r, dy_r, wheel_separation=55.6):
     """
     Računa promenu ugla robota (rotaciju oko Z ose)
     na osnovu pomeraja levo/desno PMW3360 senzora.
     """

     # Δx i Δy su pomeraji senzora u telu robota (lokalne koordinate)
     # Pretpostavka: senzori su poravnati i gledaju u istom pravcu

     # Razlika u translaciji duž napred (x) ose daje rotaciju
     delta_theta = (dx_r - dx_l) / wheel_separation

     # Srednja translacija robota (napred, bočno)
     dx_center = (dx_l + dx_r) / 2
     dy_center = (dy_l + dy_r) / 2

     return math.degrees(delta_theta), delta_theta, dx_center, dy_center



    def get_rotation_from_vectors(self, vector_a, vector_b):
        ax, ay = vector_a[0], vector_a[1]
        bx, by = vector_b[0], vector_b[1]

        xc = (ax + bx)/2
        yc = (ay + by)/2
        dx = bx - ax
        dy = by - ay
        phi = math.atan2(dy, dx)
        angle = self.wrap_to_pi(phi + 1 * math.pi/2)
        # dot = ax*bx + ay*by
        # cross = ax*by - ay*bx
        # if (ax*ax + ay*ay) == 0 or (bx*bx + by*by) == 0:
        #     return 0.0
        # angle = math.atan2(cross, dot)

        #dot_product = self.get_dot_product(vector_a, vector_b)
        #length_a = self.get_vector_length(vector_a)
        #length_b = self.get_vector_length(vector_b)    
        # if length_a == 0 or length_b == 0:
        #     print("LENGTH ZERO")
        #     return 0.0  # Avoid division by zero

        #angle = math.acos( dot_product / (length_a * length_b) )


        
    
        return math.degrees(angle)
        
        



    def close(self):
        if self.spi:
            self.spi.close()
        # Don't call global cleanup here; let the app decide when fully done.


# =============================================================================
# MAIN (Dual-sensor demo)
# =============================================================================
def main():
    print("=" * 70)
    print("PMW3360 Dual-Sensor Test (metric output in mm)")
    print("=" * 70)

    # Choose your CS pins here
    cs_pin_a = 25
    cs_pin_b = 24

    sensor_a = None
    sensor_b = None


    try:
        # Global GPIO mode once
        GPIO.setmode(GPIO.BCM)

        sensor_a = PMW3360(
            name="A",
            spi_bus=0, spi_dev=0, cs_pin=cs_pin_a, speed_hz=2_000_000,
            min_squal=30, max_delta_x=127, max_delta_y=127, min_delta_x=-127, min_delta_y=-127,
            invert_x=False, invert_y=False, cpi_default=1600
        )

        sensor_b = PMW3360(
            name="B",
            spi_bus=0, spi_dev=0, cs_pin=cs_pin_b, speed_hz=2_000_000,
            min_squal=30, max_delta_x=127, max_delta_y=127, min_delta_x=-127, min_delta_y=-127,
            invert_x=False, invert_y=False, cpi_default=1600
        )

    except KeyboardInterrupt:
        print("\n\nStopped by user.")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Close both sensors and clean up GPIO once
        try:
            if sensor_a is not None: sensor_a.close()
            if sensor_b is not None: sensor_b.close()
        finally:
            GPIO.cleanup()
        print("Resources released.")

if __name__ == "__main__":
    main()

