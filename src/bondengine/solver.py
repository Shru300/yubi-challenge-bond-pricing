"""Safeguarded Newton-bisection root finder for strictly decreasing functions."""
from __future__ import annotations

from typing import Callable, Tuple


def solve_decreasing(
    fn: Callable[[float], Tuple[float, float]],
    lo: float,
    hi: float,
    x0: float,
    tol_x: float = 1e-14,
    tol_f: float = 1e-12,
    max_iter: int = 200,
) -> float:
    """fn(x) -> (f, f'). Requires f(lo) >= 0 >= f(hi). Always converges (bisection fallback)."""
    flo, _ = fn(lo)
    fhi, _ = fn(hi)
    if flo < 0 or fhi > 0:
        raise ValueError("root not bracketed: target price unattainable in yield range")
    x = min(max(x0, lo), hi)
    for _ in range(max_iter):
        fx, dfx = fn(x)
        if abs(fx) <= tol_f:
            return x
        if fx > 0:
            lo = x
        else:
            hi = x
        xn = x - fx / dfx if dfx != 0.0 else 0.5 * (lo + hi)
        if not (lo < xn < hi):
            xn = 0.5 * (lo + hi)
        if abs(xn - x) <= tol_x:
            return xn
        x = xn
    raise RuntimeError("yield solver did not converge")
