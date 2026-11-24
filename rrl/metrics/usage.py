"""Sum the charges recorded by the subject adapter, preserving missing prices."""

from decimal import Decimal


def spend(decisions: list[dict]) -> tuple[float, float | None]:
    priced = [d["usage"]["usd"] for d in decisions if d["usage"] is not None]
    known = float(sum(Decimal(str(usd)) for usd in priced))
    return known, known if len(priced) == len(decisions) else None
