"""Plots of simulated data (data/make_data.py). A function gets the figure in its final size and draws into it."""

import csv
from pathlib import Path

import numpy as np

from manim_studio.figure import step, style

DATA = Path(__file__).parents[2] / "data"


def table(name: str) -> dict[str, np.ndarray]:
    with (DATA / name).open(newline="") as file:
        rows = list(csv.DictReader(file))
    return {key: np.array([float(row[key]) for row in rows]) for key in rows[0]}


def training(fig):
    data = table("training.csv")
    ax = fig.subplots()
    ax.set(xlabel="Epoch", ylabel="Validation error", xlim=(0, 60), ylim=(0, 1.05))
    ax.grid(axis="y")
    step("axes")
    for name, offset, side in (("Baseline", 6, "bottom"), ("Proposed", -6, "top")):
        ax.plot(data["epoch"], data[name], label=name)
        ax.annotate(
            name,
            (60, data[name][-1]),
            xytext=(0, offset),
            textcoords="offset points",
            ha="right",
            va=side,
        )
        step(name)


def spectrogram_and_errors(fig):
    values = np.loadtxt(DATA / "spectrogram.csv", delimiter=",")
    errors = table("errors.csv")
    left, right = fig.subplots(1, 2, width_ratios=[1, 1.4])
    image = left.imshow(
        values,
        extent=(0, 1, 0, 4),
        vmin=-60,
        origin="lower",
        aspect="auto",
        interpolation="nearest",
    )
    left.set(xlabel="Time (s)", ylabel="Frequency (kHz)", title="(a)")
    fig.colorbar(image, ax=left, label="Power (dB)")
    classes = np.arange(len(errors["class"]))
    for i, name in enumerate(("Baseline", "Proposed")):
        right.bar(
            classes + 0.2 * (2 * i - 1),
            errors[name],
            0.38,
            yerr=errors[f"{name} sd"],
            label=name,
            hatch=("", "////")[i],
            edgecolor=style.background,
            error_kw={"elinewidth": 0.8, "ecolor": style.ink},
        )
    right.set(
        xlabel="Class",
        ylabel="Error",
        title="(b)",
        xticks=classes,
        xticklabels=[f"C{int(c)}" for c in errors["class"]],
    )
    right.legend(ncols=2, loc="upper left", bbox_to_anchor=(0, 1.0))
    right.set_ylim(0, 1)
