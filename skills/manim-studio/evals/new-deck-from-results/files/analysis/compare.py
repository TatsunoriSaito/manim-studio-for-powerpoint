"""Gradient descent and heavy ball on the convex quadratic f(x) = x^T A x / 2."""

from pathlib import Path

import numpy as np

A = np.diag([1.0, 25.0])  # condition number 25
START = np.array([4.0, 1.0])
STEPS = 60


def run(rate, momentum):
    x, previous = START.copy(), START.copy()
    path = [x.copy()]
    for _ in range(STEPS):
        x, previous = x - rate * A @ x + momentum * (x - previous), x
        path.append(x.copy())
    return np.array(path)


def main():
    out = Path(__file__).parent.parent / "results"
    out.mkdir(exist_ok=True)
    small, large = 1.0, 25.0
    k = np.sqrt(large / small)
    runs = {
        "gd": run(2 / (small + large), 0.0),
        "heavy_ball": run((2 / (np.sqrt(large) + np.sqrt(small))) ** 2, ((k - 1) / (k + 1)) ** 2),
    }
    table = [np.arange(STEPS + 1)]
    header = ["step"]
    for name, path in runs.items():
        table += [path[:, 0], path[:, 1], 0.5 * np.einsum("ij,jk,ik->i", path, A, path)]
        header += [f"{name}_x1", f"{name}_x2", f"{name}_loss"]
    np.savetxt(
        out / "trajectories.csv",
        np.array(table).T,
        "%.6g",
        ",",
        header=",".join(header),
        comments="",
    )


if __name__ == "__main__":
    main()
