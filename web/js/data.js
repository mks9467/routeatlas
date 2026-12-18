// Load the app's data files (relative to the page) and index them.
const TABLE = (() => {
  const t = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[n] = c >>> 0;
  }
  return t;
})();

export function crc32(s) {
  let c = 0xffffffff;
  for (const b of new TextEncoder().encode(s)) c = TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

export const bucketOf = (code) => crc32(code) % 32;

async function readJson(fetchFn, path, onBytes) {
  const res = await fetchFn(path);
  if (!res.ok) throw new Error(`Could not load ${path} (${res.status})`);
  if (!res.body || !res.body.getReader) return res.json();
  const reader = res.body.getReader();
  const chunks = [];
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    onBytes(value.length);
  }
  const all = new Uint8Array(chunks.reduce((n, c) => n + c.length, 0));
  let o = 0;
  for (const c of chunks) { all.set(c, o); o += c.length; }
  return JSON.parse(new TextDecoder().decode(all));
}

export async function loadCore(fetchFn = (u) => fetch(u), onProgress = () => {}, base = "data/") {
  let bytes = 0;
  const tick = (n) => { bytes += n; onProgress(bytes); };
  const names = ["airports", "airlines", "routes", "countries", "metros", "meta", "changes"];
  const loaded = await Promise.all(names.map((n) => readJson(fetchFn, `${base}${n}.json`, tick)));
  const [airports, airlines, routes, countries, metros, meta, changes] = loaded;
  const db = {
    base, fetchFn, countries, metros, meta, changes, routes,
    airports: new Map(airports.map((a) => [a.i, { ...a, deg: 0 }])),
    airlines: new Map(airlines.map((l) => [l.id, l])),
    byAirport: new Map(),
    _sched: new Map(), _climate: null,
  };
  for (const r of routes) {
    for (const [o, d] of [[r.a, r.b], [r.b, r.a]]) {
      if (!db.byAirport.has(o)) db.byAirport.set(o, []);
      db.byAirport.get(o).push({ dest: d, route: r, carriers: r.s });
    }
  }
  for (const [code, list] of db.byAirport) {
    const a = db.airports.get(code);
    if (a) a.deg = list.length;
  }
  return db;
}

export const destCount = (db, iata) => db.byAirport.get(iata)?.length || 0;

export function routeBetween(db, a, b) {
  return db.byAirport.get(a)?.find((x) => x.dest === b)?.route || null;
}

function loadBucket(db, b) {
  if (!db._sched.has(b)) {
    const name = `${db.base}schedules/${String(b).padStart(2, "0")}.json`;
    db._sched.set(b, readJson(db.fetchFn, name, () => {}).catch(() => ({})));
  }
  return db._sched.get(b);
}

export async function loadSchedules(db, iata) {
  return (await loadBucket(db, bucketOf(iata)))[iata] || {};
}

// Every schedule file (for filters over the whole network); resolves to a lookup by airport.
export async function loadAllSchedules(db) {
  const all = Object.assign({}, ...(await Promise.all(Array.from({ length: 32 }, (_, b) => loadBucket(db, b)))));
  return (iata) => all[iata] || {};
}

export function loadClimate(db) {
  if (!db._climate) db._climate = readJson(db.fetchFn, `${db.base}climate.json`, () => {}).catch(() => ({}));
  return db._climate;
}
