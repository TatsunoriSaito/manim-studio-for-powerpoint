"""Write the simulated data of the example figures. Nothing here was measured."""

from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
rng = np.random.default_rng(0)

# Validation error of two made-up methods.
epoch = np.arange(1, 61)
curves = [
    floor + drop * np.exp(-epoch / rate) + rng.normal(0, 0.012, 60)
    for floor, drop, rate in ((0.34, 0.6, 14), (0.21, 0.68, 9))
]
np.savetxt(
    HERE / "training.csv",
    np.column_stack([epoch, *curves]),
    fmt=["%d", "%.4f", "%.4f"],
    delimiter=",",
    header="epoch,Baseline,Proposed",
    comments="",
)

# Spectrogram of a rising chirp and a constant tone in noise: 1 s at 8 kHz.
rate, window, hop = 8000, 256, 124
t = np.arange(rate) / rate
signal = np.sin(2 * np.pi * (400 * t + 1200 * t**2)) + 0.4 * np.sin(2 * np.pi * 3200 * t)
signal += rng.normal(0, 0.3, rate)
frames = np.lib.stride_tricks.sliding_window_view(signal, window)[::hop] * np.hanning(window)
power = np.abs(np.fft.rfft(frames, axis=1)[:, :128].T) ** 2
power = power.reshape(64, 2, -1).mean(axis=1)
np.savetxt(HERE / "spectrogram.csv", 10 * np.log10(power / power.max()), fmt="%.2f", delimiter=",")

# Error of the two methods in six classes: mean and standard deviation over ten runs.
base = rng.uniform(0.45, 0.68, 6)
runs = [level[:, None] + rng.normal(0, 0.035, (6, 10)) for level in (base, base * 0.78)]
rows = [np.arange(1, 7), *(f(r, axis=1) for r in runs for f in (np.mean, np.std))]
np.savetxt(
    HERE / "errors.csv",
    np.column_stack(rows),
    fmt=["%d"] + ["%.3f"] * 4,
    delimiter=",",
    header="class,Baseline,Baseline sd,Proposed,Proposed sd",
    comments="",
)
