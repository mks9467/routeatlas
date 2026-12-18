// Boot: load data and the world outline, create the globe. Views are wired in views/ (Task 17).
import { loadCore } from "./data.js";
import { createGlobe } from "./globe.js";

const progress = document.getElementById("progress");
const fmtBytes = (n) => `${(n / 1048576).toFixed(1)} MB`;

async function boot() {
  const [db, world] = await Promise.all([
    loadCore(undefined, (n) => { progress.textContent = fmtBytes(n); }),
    fetch("data/countries-50m.json").then((r) => r.json()),
  ]);
  const api = createGlobe(document.getElementById("map"), db, world);
  window.__ra = { map: api.map, api, db, dests: (c) => (db.byAirport.get(c) || []).map((x) => ({ iata: x.dest })) };
  await api.ready;
  document.getElementById("loading").hidden = true;
  document.documentElement.dataset.ready = "1";
}

boot().catch((e) => {
  document.getElementById("loading").textContent = `Could not start: ${e.message}`;
  throw e;
});
