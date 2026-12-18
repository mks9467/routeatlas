"""Quality gate: refuse to publish a dataset that shrank suspiciously."""
from __future__ import annotations

from collections import Counter

ROUTE_DROP, AIRPORT_DROP, SCHEDULE_DROP = 0.10, 0.05, 0.50


def _count(files, name):
    v = (files or {}).get(name)
    return len(v) if v is not None else None


def qa_check(files: dict, previous: dict | None, unresolved: list | None = None) -> tuple[str, bool]:
    problems, lines = [], ["# Data quality report", ""]
    for name, limit in (("routes.json", ROUTE_DROP), ("airports.json", AIRPORT_DROP)):
        new, old = _count(files, name), _count(previous, name)
        label = name.split(".")[0]
        lines.append(f"- {label}: {new}" + (f" (previous {old})" if old is not None else ""))
        if old and new is not None and new < old * (1 - limit):
            problems.append(f"{label} dropped from {old} to {new} (more than {int(limit * 100)}%)")
    new_s = ((files.get("meta.json") or {}).get("counts") or {}).get("scheduled_routes")
    old_s = (((previous or {}).get("meta.json") or {}).get("counts") or {}).get("scheduled_routes")
    if new_s is not None:
        lines.append(f"- routes with schedule data: {new_s}" + (f" (previous {old_s})" if old_s else ""))
    if old_s and new_s is not None and new_s < old_s * (1 - SCHEDULE_DROP):
        problems.append(f"routes with schedule data dropped from {old_s} to {new_s}")
    if unresolved:
        lines += ["", f"## Unresolved rows: {len(unresolved)}", ""]
        by_reason = Counter(u["reason"] for u in unresolved)
        lines.append(", ".join(f"{k}: {v}" for k, v in sorted(by_reason.items())))
        common = Counter((u["reason"], u["dest"] if u["reason"] == "destination" else u["airline"]) for u in unresolved)
        lines += ["", "Most common:"] + [f"- {r}: {name} ({n})" for (r, name), n in common.most_common(40)]
    ok = not problems
    lines[1:1] = ["", "**Result: OK**" if ok else "**Result: BLOCKED** — " + "; ".join(problems), ""]
    return "\n".join(lines) + "\n", ok
