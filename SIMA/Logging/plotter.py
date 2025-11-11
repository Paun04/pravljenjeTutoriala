# plot_timeseries.py
import csv
import math
import matplotlib.pyplot as plt

def read_log(path=r"C:\Users\marko\OneDrive\Desktop\Eurobot26\SIMA\Logging\odometry_log.csv"):
    t=[]; xL=[]; yL=[]; xR=[]; yR=[]; xC=[]; yC=[]; rot=[]
    with open(path) as f:
        r = csv.DictReader(f)
        for row in r:
            t.append(float(row["t"]))
            xL.append(float(row["xL"])); yL.append(float(row["yL"]))
            xR.append(float(row["xR"])); yR.append(float(row["yR"]))
            xC.append(float(row["xC"])); yC.append(float(row["yC"]))
            rot.append(float(row["rot_deg"]))
    return t, xL, yL, xR, yR, xC, yC, rot

def unwrap_degrees(deg_list):
    """Keep rotation continuous (no 180/-180 jumps)."""
    if not deg_list: return deg_list
    unwrapped=[deg_list[0]]
    for d in deg_list[1:]:
        prev = unwrapped[-1]
        delta = d - prev
        # wrap into (-180, 180]
        while delta <= -180: delta += 360
        while delta >   180: delta -= 360
        unwrapped.append(prev + delta)
    return unwrapped

def main():
    t, xL, yL, xR, yR, xC, yC, rot = read_log(r"C:\Users\marko\OneDrive\Desktop\Eurobot26\SIMA\Logging\odometry_log.csv")
    rot_unwrapped = unwrap_degrees(rot)

    import matplotlib.pyplot as plt

    fig, ax1 = plt.subplots(figsize=(10,5))

    l1, = ax1.plot(t, xC, label="x(t) [mm]")
    l2, = ax1.plot(t, yC, label="y(t) [mm]")
    ax1.set_xlabel("time [s]")
    ax1.set_ylabel("position [mm]")
    ax1.grid(True, alpha=0.3)

    ax2 = ax1.twinx()
    l3, = ax2.plot(t, rot, label="θ(t) [deg]", linestyle="--")
    ax2.set_ylabel("rotation [deg]")

    # one legend for both axes
    lines = [l1, l2, l3]
    labels = [ln.get_label() for ln in lines]
    ax1.legend(lines, labels, loc="best")
    plt.title("X(t), Y(t) and Rotation θ(t) on one graph")
    plt.tight_layout(); plt.show()

    plt.show()

if __name__ == "__main__":
    main()
