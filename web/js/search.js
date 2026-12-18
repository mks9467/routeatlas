// Airport, metro-area and country search with accent-insensitive matching.
export const norm = (s) => String(s || "").normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase().trim();

export function buildIndex(db) {
  const entries = [];
  for (const a of db.airports.values()) {
    const country = db.countries[a.cc]?.n || a.cc;
    entries.push({ type: "airport", code: a.i, icao: norm(a.c), iata: norm(a.i), name: norm(a.n), city: norm(a.m),
      words: norm(`${a.n} ${a.m}`).split(/[^a-z0-9]+/).filter(Boolean), weight: Math.log1p(a.deg || 0),
      label: a.m && !a.n.includes(a.m) ? `${a.m} · ${a.n}` : a.n, sub: country });
  }
  for (const [code, m] of Object.entries(db.metros || {})) {
    const deg = m.a.reduce((n, c) => n + (db.airports.get(c)?.deg || 0), 0);
    entries.push({ type: "metro", code, name: norm(m.n), words: norm(m.n).split(/\s+/), weight: Math.log1p(deg) + 1,
      label: `${m.n} (all airports)`, sub: m.a.join(" · ") });
  }
  for (const [cc, c] of Object.entries(db.countries || {})) {
    entries.push({ type: "country", code: cc, name: norm(c.n), words: norm(c.n).split(/\s+/), weight: 0,
      label: c.n, sub: "Country" });
  }
  return entries;
}

function score(e, q) {
  if (e.type === "airport") {
    if (q === e.iata) return 1000;
    if (q === e.icao) return 900;
    if (e.city.startsWith(q)) return 500;
    if (e.name.startsWith(q)) return 450;
  } else if (e.type === "metro") {
    if (q === e.code.toLowerCase()) return 960;
    if (e.name.startsWith(q)) return 520;
  } else if (e.name.startsWith(q)) {
    return 200;
  }
  if (e.words.some((w) => w.startsWith(q))) return e.type === "country" ? 150 : 300;
  if (e.name.includes(q) || (e.city && e.city.includes(q))) return 100;
  return 0;
}

export function search(idx, query, limit = 8) {
  const q = norm(query);
  if (!q) return [];
  const hits = [];
  for (const e of idx) {
    const s = score(e, q);
    if (s) hits.push([s + e.weight, e]);
  }
  hits.sort((x, y) => y[0] - x[0]);
  return hits.slice(0, limit).map(([, e]) => ({ type: e.type, code: e.code, label: e.label, sub: e.sub }));
}
