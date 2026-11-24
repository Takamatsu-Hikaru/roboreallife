"""Confidence limits for a binary outcome and a paired exact test."""

from math import comb, sqrt
from statistics import NormalDist


def wilson(c: int, n: int) -> list[float] | None:
    if n == 0:
        return None
    z = NormalDist().inv_cdf(0.975)
    p = c / n
    center = c + z**2 / 2
    radius = z * sqrt(n * p * (1 - p) + z**2 / 4)
    denominator = n + z**2
    return [0.0 if c == 0 else (center - radius) / denominator,
            1.0 if c == n else (center + radius) / denominator]


def mcnemar(left_only: int, right_only: int) -> float:
    """Exact two-sided binomial tail under equal discordance probabilities."""
    n = left_only + right_only
    tail = sum(comb(n, i) for i in range(min(left_only, right_only) + 1))
    return min(2 * tail, 2**n) / 2**n
