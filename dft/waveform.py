# dft/waveform.py: draws signals from a VCD file
import sys

import matplotlib
matplotlib.use("Agg")                 # draw to a file, no window needed
import matplotlib.pyplot as plt
import vcdvcd

SIGNALS = ["clk", "scan_en", "scan_in", "scan_out"]

def to_level(v):
    # VCD values are strings like '0', '1', 'x'
    if v == "1":
        return 1
    if v == "0":
        return 0
    return 0.5                        # x or z: unknown, drawn in the middle

def draw(vcd_path, title="", out_png=None):
    vcd = vcdvcd.VCDVCD(vcd_path)
    scale = 1000                      # VCD time is in ps, we plot in ns
    end = vcd.endtime / scale
    fig, axes = plt.subplots(len(SIGNALS), 1, sharex=True, figsize=(9, 5))
    for ax, sig in zip(axes, SIGNALS):
        name = [n for n in vcd.signals if n.endswith("." + sig)][0]
        tv = vcd[name].tv             # list of (time, value) changes
        times = [t / scale for t, v in tv] + [end]
        levels = [to_level(v) for t, v in tv]
        levels.append(levels[-1])
        ax.step(times, levels, where="post")
        ax.set_ylabel(sig, rotation=0, ha="right")
        ax.set_yticks([0, 1])
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    axes[0].set_title(title)
    axes[-1].set_xlabel("time (ns)")
    fig.tight_layout()
    if out_png:
        fig.savefig(out_png)
    return fig

if __name__ == "__main__":
    draw(sys.argv[1], sys.argv[1], "waveform.png")
    print("saved waveform.png")