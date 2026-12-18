"""Turn one aircraft's daily trace (readsb trace_full JSON) into flight legs."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

AIRLINE_CALLSIGN = re.compile(r"^([A-Z]{3})(\d{1,4}[A-Z]{0,2})$")
GROUND_GAP_S = 20 * 60
HIGH_FT = 10_000
LOW_MARGIN_FT = 4_000
MATCH_KM = 10.0
NEW_LEG = 2


@dataclass(slots=True)
class Leg:
    hex: str
    callsign: str
    operator: str
    flight_no: str
    dep: str | None
    arr: str | None
    off_ts: float
    on_ts: float
    actype: str | None
    reg: str | None
    partial_start: bool
    partial_end: bool


def _alt(p):
    a = p[3] if len(p) > 3 else None
    if a == "ground":
        return "ground"
    return a if isinstance(a, (int, float)) else None


def _airborne(p) -> bool:
    return isinstance(_alt(p), (int, float))


def _segments(points: list) -> list[list]:
    segs, cur, prev = [], [], None
    for p in points:
        flags = p[6] if len(p) > 6 and isinstance(p[6], int) else 0
        if cur and (flags & NEW_LEG or (prev is not None and _alt(prev) == "ground"
                                        and p[0] - prev[0] > GROUND_GAP_S)):
            segs.append(cur)
            cur = []
        cur.append(p)
        prev = p
    if cur:
        segs.append(cur)
    return segs


def _callsign(seg: list) -> str | None:
    c = Counter(p[8]["flight"].strip() for p in seg
                if len(p) > 8 and isinstance(p[8], dict) and (p[8].get("flight") or "").strip())
    return c.most_common(1)[0][0] if c else None


def _match(p, index) -> str | None:
    hit = index.nearest(p[1], p[2], MATCH_KM)
    if not hit:
        return None
    code = hit[0]
    a = _alt(p)
    if a == "ground" or a is None:
        return code
    return code if a <= index.elevation(code) + LOW_MARGIN_FT else None


def extract_legs(trace: dict, index) -> list[Leg]:
    base = float(trace.get("timestamp") or 0)
    legs = []
    for seg in _segments(trace.get("trace") or []):
        callsign = _callsign(seg)
        m = AIRLINE_CALLSIGN.match(callsign or "")
        if not m:
            continue
        air = [i for i, p in enumerate(seg) if _airborne(p)]
        if not air:
            continue
        i0, i1 = air[0], air[-1]
        first, last = seg[i0], seg[i1]
        partial_start = i0 == 0 and _alt(first) > HIGH_FT
        partial_end = i1 == len(seg) - 1 and _alt(last) > HIGH_FT
        dep = None if partial_start else _match(seg[i0 - 1] if i0 > 0 else first, index)
        arr = None if partial_end else _match(seg[i1 + 1] if i1 + 1 < len(seg) else last, index)
        legs.append(Leg(hex=trace.get("icao"), callsign=callsign, operator=m.group(1), flight_no=m.group(2),
                        dep=dep, arr=arr, off_ts=base + first[0], on_ts=base + last[0],
                        actype=trace.get("t"), reg=trace.get("r"),
                        partial_start=partial_start, partial_end=partial_end))
    return legs
