
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

xy_filename = "{{ inputs.parameters.xy_filename }}"
plot_filename = "{{ inputs.parameters.plot_filename }}"

xy_path = Path("/tmp/xy_files") / xy_filename
plot_path = Path("/tmp/xy_files") / plot_filename

try:
    two_theta, intensity = np.loadtxt(str(xy_path), unpack=True)

    plt.figure()
    plt.plot(two_theta, intensity)
    plt.xlabel("2theta (deg)")
    plt.ylabel("Intensity (Arb. Units)")
    plt.title(xy_path.stem)
    plt.savefig(str(plot_path))
    plt.close()
except Exception as e:
    print(f"{xy_filename} is not xy? :, {e} skipping plot")
