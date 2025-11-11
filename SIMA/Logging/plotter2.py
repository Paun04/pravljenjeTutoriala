import csv, matplotlib.pyplot as plt

t=[]; xL=[]; yL=[]; xR=[]; yR=[]; xC=[]; yC=[]; rot=[]
with open(r"C:\Users\marko\OneDrive\Desktop\Eurobot26\SIMA\Logging\odometry_log.csv") as f:
    r = csv.DictReader(f)
    for row in r:
        t.append(float(row["t"]))
        xL.append(float(row["xL"])); yL.append(float(row["yL"]))
        xR.append(float(row["xR"])); yR.append(float(row["yR"]))
        xC.append(float(row["xC"])); yC.append(float(row["yC"]))
        rot.append(float(row["rot_deg"]))

# Trajectories
plt.figure()
plt.plot(xL, yL, label="Left sensor")
plt.plot(xR, yR, label="Right sensor")
plt.plot(xC, yC, label="Center")
plt.axis("equal"); plt.legend(); plt.title("Tracks (mm)")
plt.xlabel("X (mm)"); plt.ylabel("Y (mm)")
plt.show()

# Rotation over time
plt.figure()
plt.plot(t, rot)
plt.title("Rotation (deg) vs time"); plt.xlabel("t (s)"); plt.ylabel("deg")
plt.show()
