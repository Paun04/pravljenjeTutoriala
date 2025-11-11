# as5600.py
# Requires: pip install smbus2
from smbus2 import SMBus

class AS5600:
    I2C_ADDR = 0x36

    # Register map (only the essentials)
    REG_ZPOS      = 0x01  # Zero position (MSB:0x01, LSB:0x02)
    REG_MPOS      = 0x03  # Max position
    REG_MANG      = 0x05  # Max angle
    REG_CONF      = 0x07  # Configuration (MSB:0x07, LSB:0x08)
    REG_STATUS    = 0x0B
    REG_RAW_ANGLE = 0x0C  # 12-bit raw angle
    REG_ANGLE     = 0x0E  # 12-bit scaled angle
    REG_AGC       = 0x1A
    REG_MAGNITUDE = 0x1B  # (MSB:0x1B, LSB:0x1C)
    REG_BURN      = 0xFF  # Burn command

    # STATUS bits
    STATUS_MD = 1 << 5  # Magnet detected
    STATUS_ML = 1 << 4  # Magnet too weak
    STATUS_MH = 1 << 3  # Magnet too strong

    def __init__(self, bus: int = 1, address: int = I2C_ADDR):
        self.bus_num = bus
        self.addr = address
        self.bus = SMBus(bus)

    # ------------------ Low-level helpers ------------------
    def _read_u8(self, reg):
        return self.bus.read_byte_data(self.addr, reg)

    def _write_u8(self, reg, val):
        self.bus.write_byte_data(self.addr, reg, val & 0xFF)

    def _read_u16(self, msb_reg):
        """Read big-endian 16-bit starting at msb_reg."""
        msb = self._read_u8(msb_reg)
        lsb = self._read_u8(msb_reg + 1)
        return (msb << 8) | lsb

    def _write_u16(self, msb_reg, value):
        """Write big-endian 16-bit starting at msb_reg."""
        self._write_u8(msb_reg, (value >> 8) & 0xFF)
        self._write_u8(msb_reg + 1, value & 0xFF)

    # ------------------ Core readings ------------------
    def raw_angle(self) -> int:
        """12-bit raw angle [0..4095]. Not affected by ZPOS/MANG."""
        return self._read_u16(self.REG_RAW_ANGLE) & 0x0FFF

    def angle(self) -> int:
        """12-bit scaled angle [0..4095], affected by ZPOS/MANG."""
        return self._read_u16(self.REG_ANGLE) & 0x0FFF

    def angle_deg(self, use_scaled: bool = True) -> float:
        """Angle in degrees (0..360)."""
        val = self.angle() if use_scaled else self.raw_angle()
        return (val * 360.0) / 4096.0

    # ------------------ Magnet diagnostics ------------------
    def status(self) -> int:
        return self._read_u8(self.REG_STATUS)

    def magnet_detected(self) -> bool:
        return bool(self.status() & self.STATUS_MD)

    def magnet_too_weak(self) -> bool:
        return bool(self.status() & self.STATUS_ML)

    def magnet_too_strong(self) -> bool:
        return bool(self.status() & self.STATUS_MH)

    def agc(self) -> int:
        """Automatic gain control value [0..255]."""
        return self._read_u8(self.REG_AGC)

    def magnitude(self) -> int:
        """Magnitude of the CORDIC vector (10-bit nominal)."""
        return self._read_u16(self.REG_MAGNITUDE)

    # ------------------ Zero/max angle setup ------------------
    def set_zero_position_now(self, use_raw: bool = True):
        """
        Set ZPOS to the current angle.
        If use_raw=True, uses RAW_ANGLE (independent of previous scaling).
        """
        current = self.raw_angle() if use_raw else self.angle()
        self._write_u16(self.REG_ZPOS, current & 0x0FFF)

    def set_zero_position(self, zpos_12bit: int):
        """Manually set ZPOS (0..4095)."""
        self._write_u16(self.REG_ZPOS, zpos_12bit & 0x0FFF)

    def set_max_angle(self, maxangle_12bit: int):
        """
        Set MANG (0..4095). With ZPOS, this defines the 'scaled' 0..MANG range.
        If you want 360° scaling, set MANG to 4095 (default).
        """
        self._write_u16(self.REG_MANG, maxangle_12bit & 0x0FFF)

    def set_max_position(self, mpos_12bit: int):
        """
        Set MPOS (0..4095). Optional “end-stop” for watchdog features.
        Most applications don’t need this; leave default unless you know you do.
        """
        self._write_u16(self.REG_MPOS, mpos_12bit & 0x0FFF)

    # ------------------ Configuration helpers ------------------
    def read_conf(self) -> int:
        """Return 16-bit CONF register."""
        return self._read_u16(self.REG_CONF)

    def write_conf(self, conf: int):
        """Write 16-bit CONF register."""
        self._write_u16(self.REG_CONF, conf & 0x3FFF)  # 14-bit used per datasheet

    def set_conf(self, *, power_mode=None, hysteresis=None, output_stage=None,
                 pwm_freq=None, slow_filter=None, fast_filter=None, watchdog=None):
        """
        Convenience setter for common CONF fields.
        Args (use datasheet enums):
          power_mode: 0=Nom, 1=LPM1, 2=LPM2, 3=LPM3       (PM bits)
          hysteresis: 0=off,1=low,2=med,3=high            (HYST bits)
          output_stage: 0=analog,1=PWM                    (OUTS bits)
          pwm_freq: 0..3                                  (PWMF bits)
          slow_filter: 0..3                               (SF bits)
          fast_filter: 0..7                               (FF bits)
          watchdog: 0=off, 1=on                           (WD bit)
        """
        conf = self.read_conf()
        # Bitfield map per datasheet (CONF: 14 bits total)
        # [PM1:PM0][HYST1:HYST0][OUTS1:OUTS0][PWMF1:PWMF0][SF1:SF0][FTH2:FTH0][WD]
        # MSB ................. to LSB (positions shown below)
        def set_field(val, shift, mask):
            nonlocal conf
            if val is None:
                return
            conf &= ~(mask << shift)
            conf |= ((val & mask) << shift)

        set_field(power_mode, 13-1, 0b11)   # PM at bits 13:12
        set_field(hysteresis, 11-1, 0b11)   # HYST at bits 11:10
        set_field(output_stage, 9-1, 0b11)  # OUTS at bits 9:8
        set_field(pwm_freq, 7-1, 0b11)      # PWMF at bits 7:6
        set_field(slow_filter, 5-1, 0b11)   # SF at bits 5:4
        set_field(fast_filter, 2, 0b111)    # FTH at bits 3:1 (shift 2 because 3 bits)
        if watchdog is not None:
            if watchdog:
                conf |= 0b1  # WD bit0
            else:
                conf &= ~0b1

        self.write_conf(conf)

    # ------------------ Utility ------------------
    def close(self):
        try:
            self.bus.close()
        except Exception:
            pass



if __name__ == "__main__":
    import time

    # Two sensors on two I²C buses:
    # /dev/i2c-1  -> bus=1
    # /dev/i2c-2  -> bus=2
    s1 = AS5600(bus=1)  # sensor on /dev/i2c-1
    s2 = AS5600(bus=0)  # sensor on /dev/i2c-2

    # If you changed addresses with ADDR pin, set address=0xXX accordingly:
    # s1 = AS5600(bus=1, address=0x36)
    # s2 = AS5600(bus=2, address=0x36)

    sensors = [
        ("i2c-1", s1),
        ("i2c-2", s2),
    ]

    def diag_line(name, dev: AS5600):
        st = dev.status()
        md = "OK" if (st & AS5600.STATUS_MD) else "NO_MAG"
        if (st & AS5600.STATUS_ML): md = "WEAK"
        if (st & AS5600.STATUS_MH): md = "STRONG"
        deg = dev.angle_deg(use_scaled=True)
        raw = dev.raw_angle()
        agc = dev.agc()
        return f"{name:6s}  {deg:7.2f}°  raw={raw:4d}  AGC={agc:3d}  MAG={md}"

    try:
        # One-time quick status print
        print("Startup diagnostics:")
        for name, dev in sensors:
            try:
                print(" ", diag_line(name, dev))
            except Exception as e:
                print(f"  {name:6s}  ERROR: {e}")
        print("\nStreaming (Ctrl+C to stop):")

        # Continuous read
        while True:
            lines = []
            for name, dev in sensors:
                try:
                    lines.append(diag_line(name, dev))
                except Exception as e:
                    lines.append(f"{name:6s}  ERROR: {e}")
            print(" | ".join(lines))
            time.sleep(0.05)  # 20 Hz
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        # Always close the SMBus handles
        for _, dev in sensors:
            dev.close()
