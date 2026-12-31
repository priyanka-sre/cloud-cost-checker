"""Rules that decide whether a resource is wasting money."""
import math
from dataclasses import dataclass

# Thresholds are starting points. Tune them for your own workloads.
IDLE_CPU_MAX = 5.0         # percent: an instance that never goes above this is idle
OVERSIZED_CPU_MAX = 40.0   # percent: peak CPU below this suggests a smaller size
OVERSIZED_MEM_MAX = 40.0   # percent: peak memory below this as well
# Assumption: one size down costs about half. Check real prices before acting.
RIGHTSIZE_SAVING = 0.5


@dataclass(frozen=True)
class Finding:
    resource_id: str
    problem: str
    action: str
    monthly_saving: float


def _number(row, field):
    """Return the field as a number, or None when it was not measured."""
    value = (row.get(field) or "").strip()
    if not value:
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be zero or more, got {value!r}")
    return number


def check(row):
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
        if cpu < IDLE_CPU_MAX:
            return Finding(resource_id, "idle instance", "stop or delete", cost)
        if memory is not None and cpu < OVERSIZED_CPU_MAX and memory < OVERSIZED_MEM_MAX:
            return Finding(resource_id, "oversized instance", "move down one size",
                           cost * RIGHTSIZE_SAVING)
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
