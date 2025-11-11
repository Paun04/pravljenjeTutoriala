from pathlib import Path
import csv, time, atexit, os

class OdometryLogger:
    def __init__(self, path="odometry_log2.csv"):
        # Resolve to an absolute path and create directory if needed
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)

        # Decide if we need a header (file doesn't exist OR is empty)
        need_header = (not self.path.exists()) or (self.path.stat().st_size == 0)

        # Open with newline="" for csv and line buffering (buffering=1)
        self.f = open(self.path, "a", newline="", buffering=1)
        self.w = csv.writer(self.f)

        if need_header:
            self.w.writerow([
                "t",
                "dxL","dyL","squalL","filtL",
                "dxR","dyR","squalR","filtR",
                "xL","yL","xR","yR",
                "xC","yC","rot_deg"
            ])
            self.f.flush()

        self.t0 = time.time()
        self.count = 0

        print(f"[OdometryLogger] Logging to: {self.path}")
        atexit.register(self.close)

    def log(self, data_a, data_b, xL, yL, xR, yR, xC, yC, rot_deg):
        t = time.time() - self.t0
        self.w.writerow([
            f"{t:.6f}",
            data_a.get("dx_mm", 0.0), data_a.get("dy_mm", 0.0), data_a.get("squal", 0), int(bool(data_a.get("filtered", False))),
            data_b.get("dx_mm", 0.0), data_b.get("dy_mm", 0.0), data_b.get("squal", 0), int(bool(data_b.get("filtered", False))),
            xL, yL, xR, yR,
            xC, yC, rot_deg
        ])
        self.f.flush()  # Make sure it hits disk
        self.count += 1
        if self.count % 200 == 0:
            print(f"[OdometryLogger] Rows written: {self.count}")

    def close(self):
        try:
            if not self.f.closed:
                self.f.flush()
                self.f.close()
                print(f"[OdometryLogger] Closed. Total rows: {self.count}")
        except Exception as e:
            print(f"[OdometryLogger] Close error: {e}")
