"""Price elasticity of demand (log-log OLS) and price-yield elasticity."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence, Tuple

_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306,
        9: 2.262, 10: 2.228, 15: 2.131, 20: 2.086, 30: 2.042}


def _t_crit(df: int) -> float:
    keys = [k for k in _T95 if k <= df]
    return _T95[max(keys)] if keys else 1.96 if df > 30 else _T95[1]


@dataclass(frozen=True)
class ElasticityFit:
    epsilon: float
    stderr: float
    ci95: Tuple[float, float]
    r2: float
    n: int

    @property
    def regime(self) -> str:
        a = abs(self.epsilon)
        return "elastic (cut price -> revenue up)" if a > 1.0 else "inelastic (raise price -> revenue up)"


def fit_demand_elasticity(prices: Sequence[float], quantities: Sequence[float]) -> ElasticityFit:
    """ln Q = a + eps * ln P  ->  eps = (dQ/Q)/(dP/P), constant-elasticity demand."""
    n = len(prices)
    if n != len(quantities) or n < 3:
        raise ValueError("need >= 3 aligned observations")
    if min(prices) <= 0 or min(quantities) <= 0:
        raise ValueError("prices and quantities must be positive")
    x = [math.log(p) for p in prices]
    y = [math.log(q) for q in quantities]
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx < 1e-18:
        raise ValueError("no price variation: elasticity not identified")
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    eps = sxy / sxx
    a0 = my - eps * mx
    sse = sum((b - (a0 + eps * a)) ** 2 for a, b in zip(x, y))
    syy = sum((b - my) ** 2 for b in y)
    se = math.sqrt(sse / (n - 2) / sxx)
    tc = _t_crit(n - 2)
    r2 = 1.0 - sse / syy if syy > 0 else 1.0
    return ElasticityFit(eps, se, (eps - tc * se, eps + tc * se), r2, n)


def demand_at_price(eps: float, p0: float, q0: float, p1: float) -> float:
    return q0 * (p1 / p0) ** eps


def price_yield_elasticity(modified_duration: float, y: float) -> float:
    """(dP/P)/(dy/y) = -ModDur * y."""
    return -modified_duration * y
