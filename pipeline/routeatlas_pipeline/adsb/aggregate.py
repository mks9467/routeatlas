"""Aggregate observed flight legs into per-route schedules: weekday x month grid, times, aircraft."""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
from math import ceil
from statistics import median, median_low
from zoneinfo import ZoneInfo

from ..routes import NOT_SEEN, SEASONAL
from .legs import Leg

TAXI_OUT_MIN = 15        # takeoff happens about this long after the scheduled gate departure
TAXI_TOTAL_MIN = 20      # added to airborne time to approximate gate-to-gate block time
CLUSTER_MIN = 20
CLUSTER_SHARE = 0.15
AC_SHARE = 0.10
RECENT_WEEKS = 4
NOT_SEEN_WEEKS = 6
COVERAGE_MIN = 0.5
COVERAGE_MIN_ROUTES = 2
OBS_ONLY_DATES, OBS_ONLY_WEEKS = 4, 3
AIRLINER_SHARE = 0.8
# Airliner and regional types; business jets and light aircraft (NetJets and the like) never make a route.
AIRLINER = re.compile(r"^(A3\d\d|A3[0-9][A-Z0-9N]|A[12]\dN|A31[89]|A3[2-4]\d|A35K|A388|B3[789X]M|B7[0-9][0-9A-Z]|BCS[13]|"
                      r"E1[79]\d|E2[79]\d|E75[LS]|CRJ\w|AT[4-7]\d|DH8\w|SU95|C919|ARJ\w|F[17]0|F100|B712|MD[89]\w|"
                      r"RJ\w\w|SF34|D328|J328|L410|DHC6|B190|JS41|C208|Y12|MA60)$")
STITCH_GAP_S = 3 * 3600


@lru_cache(maxsize=None)
def _zone(name: str) -> ZoneInfo:
    return ZoneInfo(name)


def _week(d: dt.date) -> tuple[int, int]:
    return d.isocalendar()[:2]


def stitch(legs: list[Leg]) -> list[Leg]:
    """Join a leg cut at midnight UTC (partial_end) with its continuation the next day (partial_start)."""
    out: list[Leg] = []
    for leg in sorted(legs, key=lambda x: (x.hex or "", x.off_ts)):
        if out:
            p = out[-1]
            if (p.hex == leg.hex and p.partial_end and leg.partial_start
                    and 0 <= leg.off_ts - p.on_ts < STITCH_GAP_S
                    and (not p.callsign or not leg.callsign or p.callsign == leg.callsign)):
                out[-1] = replace(p, arr=leg.arr, on_ts=leg.on_ts, partial_end=leg.partial_end)
                continue
        out.append(leg)
    return out


def infer_ends(legs: list[Leg]) -> list[Leg]:
    """Fill a missing end from the callsign's usual complete pair (seen at least twice)."""
    pairs: dict[str, Counter] = defaultdict(Counter)
    for leg in legs:
        if leg.dep and leg.arr:
            pairs[leg.callsign][(leg.dep, leg.arr)] += 1
    best = {c: cnt.most_common(1)[0] for c, cnt in pairs.items()}
    out = []
    for leg in legs:
        if (not leg.dep or not leg.arr) and (leg.dep or leg.arr) and leg.callsign in best:
            (d, a), n = best[leg.callsign]
            if n >= 2 and leg.dep in (None, d) and leg.arr in (None, a):
                leg = replace(leg, dep=leg.dep or d, arr=leg.arr or a)
        out.append(leg)
    return out


def _clusters(minutes: list[int]) -> list[str]:
    xs = sorted(minutes)
    groups: list[list[int]] = []
    for x in xs:
        if groups and x - groups[-1][-1] <= CLUSTER_MIN:
            groups[-1].append(x)
        else:
            groups.append([x])
    keep = sorted((g for g in groups if len(g) >= CLUSTER_SHARE * len(xs)), key=len, reverse=True)[:3]
    return sorted(f"{median_low(g) // 60:02d}:{median_low(g) % 60:02d}" for g in keep)


def _stats(recs: list[tuple], recent: list, denom: Counter) -> dict:
    dates = {r[0] for r in recs}
    g = [0] * 12
    for (m, w), n in Counter((d.month, d.weekday()) for d in dates).items():
        den = denom.get((m, w), 0)
        if den == 0 or n / den >= 0.5:
            g[m - 1] |= 1 << w
    observed = list(g)
    for m in range(12):          # a weekday never sampled in a month: take it from both neighbouring months
        for w in range(7):
            if not denom.get((m + 1, w)) and observed[(m - 1) % 12] & (1 << w) and observed[(m + 1) % 12] & (1 << w):
                g[m] |= 1 << w
    recent_set = set(recent)
    nweeks = max(1, len(recent))
    need = 2 if len(recent) >= RECENT_WEEKS else max(1, ceil(nweeks / 2))
    by_day = Counter(d.weekday() for d in dates if _week(d) in recent_set)
    types = Counter(r[3] for r in recs if r[3])
    known = sum(types.values())
    return {
        "g": g,
        "cd": sum(1 << w for w, n in by_day.items() if n >= need),
        "fw": round(sum(1 for r in recs if _week(r[0]) in recent_set) / nweeks, 1),
        "dt": _clusters([r[1] for r in recs]),
        "ac": [[t, round(n / known, 2)] for t, n in types.most_common(3) if n / known >= AC_SHARE] if known else [],
        "bt": round(median(r[2] for r in recs)) + TAXI_TOTAL_MIN,
        "ls": max(dates).isoformat(),
        "wk": len({_week(d) for d in dates}),
    }


def aggregate(legs, sampled_days, tz: dict, routes: dict, airlines: dict, operators: dict, today=None):
    sampled = sorted(set(sampled_days))
    today = today or (sampled[-1] if sampled else dt.date.today())
    weeks = sorted({_week(d) for d in sampled})
    recent4, recent6 = weeks[-RECENT_WEEKS:], set(weeks[-NOT_SEEN_WEEKS:])
    denom = Counter((d.month, d.weekday()) for d in sampled)
    by_icao: dict[str, list[str]] = defaultdict(list)
    for aid, a in sorted(airlines.items()):
        if a.icao:
            by_icao[a.icao].append(aid)
    known_ops = set(by_icao) | set(operators)
    listed = {pair: set(r.carriers) for pair, r in routes.items()}
    serves: dict[str, set] = defaultdict(set)
    for (a, b), carriers in listed.items():
        for al in carriers:
            serves[al].update((a, b))

    obs: dict[tuple, list] = defaultdict(list)
    candidates: dict[tuple, dict] = defaultdict(lambda: {"dates": set(), "dirs": defaultdict(list)})
    ambiguous: set = set()
    for leg in infer_ends(stitch(legs)):
        if not leg.dep or not leg.arr or leg.dep == leg.arr or not tz.get(leg.dep) or leg.operator not in known_ops:
            continue
        local = dt.datetime.fromtimestamp(leg.off_ts - TAXI_OUT_MIN * 60, _zone(tz[leg.dep]))
        rec = (local.date(), local.hour * 60 + local.minute, (leg.on_ts - leg.off_ts) / 60, leg.actype)
        pair = tuple(sorted((leg.dep, leg.arr)))
        direct = by_icao.get(leg.operator, [])
        if pair in listed:
            on_route = listed[pair]
            hit = [c for c in direct if c in on_route] or [c for c in operators.get(leg.operator, []) if c in on_route]
            if not hit:
                continue            # charter, cargo, wet lease or private: not one of the listed airlines
            obs[(leg.dep, leg.arr, "*")].append(rec)
            if len(hit) == 1:
                obs[(leg.dep, leg.arr, hit[0])].append(rec)
            else:
                ambiguous.add(pair)
        elif direct:
            c = candidates[(pair, direct[0])]
            c["dates"].add(rec[0])
            c["dirs"][(leg.dep, leg.arr)].append(rec)

    observed_only: dict[tuple, set] = defaultdict(set)
    for (pair, al), c in sorted(candidates.items()):
        types = [r[3] for recs in c["dirs"].values() for r in recs if r[3]]
        airliners = sum(1 for t in types if AIRLINER.match(t))
        if (len(c["dates"]) >= OBS_ONLY_DATES and len({_week(d) for d in c["dates"]}) >= OBS_ONLY_WEEKS
                and len(types) >= 3 and airliners >= AIRLINER_SHARE * len(types) and set(pair) <= serves.get(al, set())):
            observed_only[pair].add(al)
            for (dep, arr), recs in c["dirs"].items():
                obs[(dep, arr, "*")].extend(recs)
                obs[(dep, arr, al)].extend(recs)

    schedules: dict = {}
    for (o, d, k), recs in sorted(obs.items()):
        schedules.setdefault(o, {}).setdefault(d, {})[k] = _stats(recs, recent4, denom)

    seen_pairs = {tuple(sorted((o, d))) for (o, d, k) in obs if k == "*"}
    per_airport: dict[str, set] = defaultdict(set)
    for pair in listed:
        for code in pair:
            per_airport[code].add(pair)
    coverage = {code: (len(ps & seen_pairs) / len(ps) if len(ps) >= COVERAGE_MIN_ROUTES else 0.0)
                for code, ps in per_airport.items()}

    flags: dict[str, dict[str, int]] = {}
    if len(weeks) >= NOT_SEEN_WEEKS:
        for (a, b), route in routes.items():
            if (a, b) in ambiguous or coverage.get(a, 0) < COVERAGE_MIN or coverage.get(b, 0) < COVERAGE_MIN:
                continue
            for al, ci in route.carriers.items():
                if ci.begins and ci.begins > today.isoformat():
                    continue
                window = set(weeks) if ci.flags & SEASONAL else recent6
                dates = [r[0] for key in ((a, b, al), (b, a, al)) for r in obs.get(key, [])]
                if not any(_week(x) in window for x in dates):
                    flags.setdefault(f"{a}|{b}", {})[al] = NOT_SEEN
    return schedules, flags, dict(observed_only), coverage
