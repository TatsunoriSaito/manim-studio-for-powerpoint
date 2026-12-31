# Convergence of gradient descent with momentum

Compares gradient descent (GD) and gradient descent with momentum (heavy ball) on a quadratic function with condition
number 25.

- `analysis/compare.py` the computation (`python analysis/compare.py`)
- `results/trajectories.csv` position (x1, x2) and objective in every iteration

## Findings

- Even with the best step size, GD converges at the rate (κ-1)/(κ+1), which is slow for a large condition number κ.
- Momentum improves the rate to (√κ-1)/(√κ+1).
- In the direction in which the contours are long, momentum carries the last step over, and moves faster along the valley.
