"""Field checks shared by the two file formats. Errors name the offending field."""

import math
from typing import Any


def check(test: bool, message: str) -> None:
    if not test:
        raise ValueError(message)


def mapping(value: Any, label: str) -> dict:
    check(isinstance(value, dict), f"{label}: expected a mapping")
    return value


def string(value: Any, label: str) -> str:
    check(isinstance(value, str) and bool(value.strip()), f"{label}: expected nonempty text")
    return value


def number(value: Any, label: str) -> float:
    check(type(value) in (int, float) and math.isfinite(value), f"{label}: expected finite number")
    return value


def integer(value: Any, label: str) -> int:
    check(type(value) is int and value >= 0, f"{label}: expected nonnegative integer")
    return value


def vector(value: Any, n: int, label: str) -> list[float]:
    check(isinstance(value, list) and len(value) == n, f"{label}: expected {n} components")
    return [number(item, label) for item in value]


def strings(value: Any, label: str) -> list[str]:
    check(isinstance(value, list), f"{label}: expected a list")
    return [string(item, label) for item in value]


CONTROL_MODES = ("ee_position", "joint_position", "continuous")
