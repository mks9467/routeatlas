// Filter model and the rule that decides whether an airline on a route passes.
import { aircraftFamily, noData, operates } from "./schedule.js";

export const SEASONAL = 1, CHARTER = 2, OBSERVED_ONLY = 4, NOT_SEEN = 8;

export function defaultFilters() {
  return { incl: [], excl: [], alliance: "any", countries: [], continents: [], dur: [0, 1440], dist: [0, 20000],
    days: [], months: [], aircraft: [], status: { year: true, seasonal: true, charter: true }, lowcost: "any",
    observedOnly: true, notSeen: true };
}

const duration = (route, origin) => (route.a === origin ? route.t[0] : route.t[1]);

function statsFor(sched, dest, carrier, carriers) {
  const s = sched?.[dest];
  if (!s) return undefined;
  return s[carrier.al] ?? (carriers.length === 1 ? s["*"] : undefined);
}

export function carrierPasses(db, route, carrier, dest, f, sched, carriers = route.s) {
  const al = db.airlines.get(carrier.al) || {};
  const ids = [carrier.al, al.p].filter(Boolean);
  if (f.incl.length && !ids.some((x) => f.incl.includes(x))) return false;
  if (ids.some((x) => f.excl.includes(x))) return false;
  if (f.alliance === "none" ? al.al : f.alliance !== "any" && al.al !== f.alliance) return false;
  if (f.lowcost === "only" && !al.lc) return false;
  if (f.lowcost === "exclude" && al.lc) return false;
  const seasonal = carrier.f & SEASONAL, charter = carrier.f & CHARTER;
  if (seasonal && !f.status.seasonal) return false;
  if (charter && !f.status.charter) return false;
  if (!seasonal && !charter && !f.status.year) return false;
  if (carrier.f & OBSERVED_ONLY && !f.observedOnly) return false;
  if (carrier.f & NOT_SEEN && !f.notSeen) return false;
  if (f.days.length || f.months.length || f.aircraft.length) {
    const st = statsFor(sched, dest, carrier, carriers);
    if (noData(st)) return false;
    if (f.aircraft.length && !(st.ac || []).some(([t]) => f.aircraft.includes(aircraftFamily(t)))) return false;
    if (f.days.length || f.months.length) {
      const ms = f.months.length ? f.months : [null];
      const ds = f.days.length ? f.days : [null];
      if (!ms.some((m) => ds.some((d) => operates(st, d, m)))) return false;
    }
  }
  return true;
}

export function filterDestinations(db, origin, f, sched) {
  const out = [];
  for (const entry of db.byAirport.get(origin) || []) {
    const dest = db.airports.get(entry.dest);
    if (!dest) continue;
    if (f.countries.length && !f.countries.includes(dest.cc)) continue;
    if (f.continents.length && !f.continents.includes(dest.ct)) continue;
    const t = duration(entry.route, origin);
    if (t < f.dur[0] || t > f.dur[1]) continue;
    if (entry.route.d < f.dist[0] || entry.route.d > f.dist[1]) continue;
    const carriers = entry.carriers.filter((c) => carrierPasses(db, entry.route, c, entry.dest, f, sched, entry.carriers));
    if (carriers.length) out.push({ ...entry, carriers });
  }
  return out;
}

// Every route in the dataset that the filters let through, with the carriers that pass on it.
// With no airport picked, a country or region matches either end and a flight time either direction;
// schedule-based filters read the schedule kept at either end (schedOf: airport code -> its schedules).
export function filterNetwork(db, f, schedOf = () => undefined) {
  const out = [];
  const bySchedule = f.days.length || f.months.length || f.aircraft.length;
  const anyDur = f.dur[0] <= 0 && f.dur[1] >= 1440;
  for (const route of db.routes) {
    const A = db.airports.get(route.a), B = db.airports.get(route.b);
    if (!A || !B) continue;
    if (f.countries.length && !f.countries.includes(A.cc) && !f.countries.includes(B.cc)) continue;
    if (f.continents.length && !f.continents.includes(A.ct) && !f.continents.includes(B.ct)) continue;
    if (route.d < f.dist[0] || route.d > f.dist[1]) continue;
    if (!anyDur && !route.t.some((t) => t >= f.dur[0] && t <= f.dur[1])) continue;
    const carriers = route.s.filter((c) => carrierPasses(db, route, c, route.b, f, schedOf(route.a), route.s)
      || (bySchedule && carrierPasses(db, route, c, route.a, f, schedOf(route.b), route.s)));
    if (carriers.length) out.push({ route, carriers });
  }
  return out;
}

export function isDefault(f) {
  return serialize(f) === "";
}

const LIST = { incl: "al", excl: "ex", countries: "co", continents: "ct", days: "d", months: "m", aircraft: "ac" };

export function serialize(f) {
  const d = defaultFilters(), p = new URLSearchParams();
  for (const [k, key] of Object.entries(LIST)) if (f[k].length) p.set(key, f[k].join("."));
  if (f.alliance !== d.alliance) p.set("all", f.alliance);
  if (f.dur[0] !== d.dur[0] || f.dur[1] !== d.dur[1]) p.set("dur", f.dur.join("-"));
  if (f.dist[0] !== d.dist[0] || f.dist[1] !== d.dist[1]) p.set("dist", f.dist.join("-"));
  const st = ["year", "seasonal", "charter"].filter((k) => f.status[k]).map((k) => k[0]).join("");
  if (st !== "ysc") p.set("st", st || "-");
  if (f.lowcost !== d.lowcost) p.set("lc", f.lowcost);
  if (!f.observedOnly) p.set("oo", "0");
  if (!f.notSeen) p.set("ns", "0");
  return p.toString();
}

export function parse(str) {
  const f = defaultFilters(), p = new URLSearchParams(str || "");
  const nums = new Set(["days", "months"]);
  for (const [k, key] of Object.entries(LIST)) {
    if (p.has(key)) f[k] = p.get(key).split(".").filter(Boolean).map((x) => (nums.has(k) ? Number(x) : x));
  }
  if (p.has("all")) f.alliance = p.get("all");
  if (p.has("dur")) f.dur = p.get("dur").split("-").map(Number);
  if (p.has("dist")) f.dist = p.get("dist").split("-").map(Number);
  if (p.has("st")) { const s = p.get("st"); f.status = { year: s.includes("y"), seasonal: s.includes("s"), charter: s.includes("c") }; }
  if (p.has("lc")) f.lowcost = p.get("lc");
  if (p.get("oo") === "0") f.observedOnly = false;
  if (p.get("ns") === "0") f.notSeen = false;
  return f;
}

// Repair a filter object read back from storage: anything malformed falls back to its default.
export function sanitize(saved) {
  const d = defaultFilters();
  if (!saved || typeof saved !== "object") return d;
  const strings = (v) => (Array.isArray(v) ? v.filter((x) => typeof x === "string") : []);
  const ints = (v, lo, hi) => (Array.isArray(v) ? v.filter((x) => Number.isInteger(x) && x >= lo && x <= hi) : []);
  const range = (v, def) => (Array.isArray(v) && v.length === 2 && v.every(Number.isFinite) ? [v[0], v[1]] : def);
  const pick = (v, allowed, def) => (allowed.includes(v) ? v : def);
  const st = saved.status && typeof saved.status === "object" ? saved.status : {};
  return {
    incl: strings(saved.incl), excl: strings(saved.excl),
    alliance: pick(saved.alliance, ["any", "star", "oneworld", "skyteam", "none"], d.alliance),
    countries: strings(saved.countries), continents: strings(saved.continents),
    dur: range(saved.dur, d.dur), dist: range(saved.dist, d.dist),
    days: ints(saved.days, 0, 6), months: ints(saved.months, 1, 12), aircraft: strings(saved.aircraft),
    status: { year: st.year !== false, seasonal: st.seasonal !== false, charter: st.charter !== false },
    lowcost: pick(saved.lowcost, ["any", "only", "exclude"], d.lowcost),
    observedOnly: saved.observedOnly !== false, notSeen: saved.notSeen !== false,
  };
}
