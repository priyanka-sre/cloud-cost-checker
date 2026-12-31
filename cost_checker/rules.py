"""Rules that decide whether a resource is wasting money."""
import math
from dataclasses import dataclass

# Starting points. Override them with --config for your own workloads.
DEFAULTS = {
    "idle_cpu_max": 5.0,        # percent: an instance that never goes above this is idle
    "oversized_cpu_max": 40.0,  # percent: peak CPU below this suggests a smaller size
    "oversized_mem_max": 40.0,  # percent: peak memory below this as well
    "rightsize_saving": 0.5,    # assumption: one size down costs about half
}


@dataclass(frozen=True)
class Finding:
    resource_id: str
    problem: str
    action: str
    monthly_saving: float


def settings(overrides=None):
    """Return the defaults with any overrides applied, rejecting mistakes."""
    result = dict(DEFAULTS)
    for name, value in (overrides or {}).items():
        if name not in DEFAULTS:
            raise ValueError(f"unknown setting {name!r}")
        upper = 1 if name == "rightsize_saving" else 100
        if not isinstance(value, (int, float)) or not 0 <= value <= upper:
            raise ValueError(f"{name} must be between 0 and {upper}")
        result[name] = value
    return result


def _number(row, field):
    """Return the field as a number, or None when it was not measured."""
    value = (row.get(field) or "").strip()
    if not value:
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be zero or more, got {value!r}")
    return number


def check(row, limits=DEFAULTS):
    """Return a Finding for one resource, or None if nothing is wrong or known."""
    kind = row["type"]
    resource_id = row["id"]
    cost = _number(row, "monthly_cost")
    if cost is None:
        raise ValueError(f"{resource_id}: monthly_cost is missing")

    if kind == "instance":
        cpu, memory = _number(row, "cpu_max"), _number(row, "mem_max")
        if cpu is None:
            return None  # no data is not the same as idle
        if cpu < limits["idle_cpu_max"]:
            return Finding(resource_id, "idle instance", "stop or delete", cost)
        if (memory is not None and cpu < limits["oversized_cpu_max"]
                and memory < limits["oversized_mem_max"]):
            return Finding(resource_id, "oversized instance", "move down one size",
                           cost * limits["rightsize_saving"])
    elif kind in ("volume", "ip"):
        if (row.get("attached") or "").strip().lower() == "no":
            name = "volume" if kind == "volume" else "IP address"
            action = "snapshot, then delete" if kind == "volume" else "release"
            return Finding(resource_id, f"unattached {name}", action, cost)
    elif kind == "load_balancer":
        if _number(row, "requests") == 0:
            return Finding(resource_id, "load balancer with no requests", "delete", cost)
    else:
        raise ValueError(f"{resource_id}: unknown type {kind!r}")
    return None
