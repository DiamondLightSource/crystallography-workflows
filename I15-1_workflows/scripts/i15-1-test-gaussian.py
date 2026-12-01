import numpy as np
import time
from scipy.optimize import curve_fit
import matplotlib.pyplot as plt

from xrpd_toolbox.fit_engine.peaks import gaussian

amplitude = int("{{`{{ inputs.parameters.amplitude }}`}}")
centre = int("{{`{{ inputs.parameters.centre }}`}}")

x = np.linspace(centre-10,centre+10,100)
y = gaussian(x, amplitude, centre, 0.5)
y_noisy = y + np.random.rand(y.shape[-1]) / 5

print(y_noisy)

artifact_path = "/tmp/gaussian.png"

plt.plot(x, y_noisy)
plt.savefig(artifact_path)
