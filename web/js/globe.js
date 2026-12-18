// The MapLibre globe: land, borders, day/night shading, airports, route arcs and moving "planes".
import { greatCircle } from "./geo.js";
import { nightCaps } from "./terminator.js";

const PALETTE = {
  light: { ocean: "#cfe4ef", land: "#f7f4ed", border: "#d6cfbf", night: "#0b2230", route: "#e2453a", glow: "#ff8a7f",
    airport: "#0f6e8c", stroke: "#ffffff", label: "#0f1a22", halo: "#ffffff", dim: "#9fb3bd", plane: "#ffffff",
    sky: "#e8f2f7", horizon: "#ffffff", nightOpacity: 0.07 },
  dark: { ocean: "#0b2733", land: "#16343e", border: "#2a5764", night: "#00070b", route: "#ff6b5d", glow: "#ff6b5d",
    airport: "#5fbfd6", stroke: "#0b2733", label: "#e7f0f3", halo: "#0b2733", dim: "#3f5d68", plane: "#fff3f1",
    sky: "#04121a", horizon: "#123845", nightOpacity: 0.13 },
};
const EMPTY = { type: "FeatureCollection", features: [] };

export function themeName() {
  const t = document.documentElement.dataset.theme;
  if (t === "dark" || t === "light") return t;
  return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function lineFeature(a, b, color, key) {
  const n = Math.max(16, Math.min(96, Math.round(Math.hypot(b.la - a.la, b.lo - a.lo) * 1.2)));
  return { type: "Feature", properties: { color, key }, geometry: { type: "LineString", coordinates: greatCircle(a.lo, a.la, b.lo, b.la, n) } };
}

function paint(p) {
  return {
    ocean: { "background-color": p.ocean },
    land: { "fill-color": p.land },
    borders: { "line-color": p.border, "line-width": 0.6 },
    night: { "fill-color": p.night, "fill-opacity": p.nightOpacity, "fill-antialias": false },
    glow: { "line-color": p.glow, "line-width": 6, "line-blur": 5, "line-opacity": 0.22 },
    routes: { "line-color": ["coalesce", ["get", "color"], p.route], "line-width": 1.5, "line-opacity": 0.85 },
    highlight: { "line-color": p.route, "line-width": 3.4 },
    planes: { "circle-radius": 2.6, "circle-color": p.plane, "circle-stroke-color": p.route, "circle-stroke-width": 1.5 },
    airports: {
      "circle-radius": ["interpolate", ["linear"], ["zoom"],
        1, ["interpolate", ["linear"], ["get", "deg"], 1, 1.3, 60, 2.6, 300, 5],
        5, ["interpolate", ["linear"], ["get", "deg"], 1, 3, 60, 5, 300, 9]],
      "circle-color": ["coalesce", ["get", "clim"], ["case", ["get", "sel"], p.route, ["get", "dest"], p.route, p.airport]],
      "circle-stroke-color": p.stroke,
      "circle-stroke-width": ["case", ["get", "sel"], 2, 0.8],
      "circle-opacity": ["case", ["get", "dim"], 0.14, 1],
      "circle-stroke-opacity": ["case", ["get", "dim"], 0.08, 1],
    },
  };
}

export function createGlobe(el, db, world) {
  let theme = themeName();
  let P = PALETTE[theme];
  const reducedMq = matchMedia("(prefers-reduced-motion: reduce)");
  let reduced = reducedMq.matches;
  const land = topojson.feature(world, world.objects.land);
  const borders = topojson.mesh(world, world.objects.countries, (a, b) => a !== b);
  const state = { sel: new Set(), dest: new Set(), clim: null, dimOthers: false, frames: 0, routes: [], selected: null };
  const pp = paint(P);

  const map = new maplibregl.Map({
    container: el,
    attributionControl: false,
    center: [12, 32], zoom: el.clientWidth < 700 ? 0.9 : 1.55, minZoom: 0.5, maxZoom: 9,
    style: {
      version: 8, projection: { type: "globe" },
      sky: { "sky-color": P.sky, "horizon-color": P.horizon, "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 1, 5, 1, 7, 0] },
      sources: {
        land: { type: "geojson", data: land },
        borders: { type: "geojson", data: borders },
        night: { type: "geojson", data: nightCaps(new Date()) },
        routes: { type: "geojson", data: EMPTY },
        highlight: { type: "geojson", data: EMPTY },
        planes: { type: "geojson", data: EMPTY },
        airports: { type: "geojson", data: EMPTY },
      },
      layers: [
        { id: "ocean", type: "background", paint: pp.ocean },
        { id: "land", type: "fill", source: "land", paint: pp.land },
        { id: "borders", type: "line", source: "borders", paint: pp.borders },
        ...[0, 1, 2, 3].map((b) => ({ id: `night-${b}`, type: "fill", source: "night", filter: ["==", ["get", "band"], b], paint: pp.night })),
        { id: "routes-glow", type: "line", source: "routes", layout: { "line-cap": "round" }, paint: pp.glow },
        { id: "routes", type: "line", source: "routes", layout: { "line-cap": "round" }, paint: pp.routes },
        { id: "highlight", type: "line", source: "highlight", layout: { "line-cap": "round" }, paint: pp.highlight },
        { id: "airports", type: "circle", source: "airports", paint: pp.airports },
        { id: "planes", type: "circle", source: "planes", paint: pp.planes },
      ],
    },
  });

  const airportFC = () => ({
    type: "FeatureCollection",
    features: [...db.airports.values()].map((a) => {
      const sel = state.sel.has(a.i), dest = state.dest.has(a.i);
      const clim = state.clim ? state.clim.get(a.i) || null : null;
      const dim = (state.dimOthers && !sel && !dest) || (state.clim !== null && !clim);
      return { type: "Feature", properties: { code: a.i, deg: a.deg, sel, dest, dim, clim },
        geometry: { type: "Point", coordinates: [a.lo, a.la] } };
    }),
  });
  // Airport codes as HTML labels (no glyph files needed): the selection and its destinations, busiest first.
  const labels = new Map();
  function refreshLabels() {
    const want = [...new Set([...state.sel, ...state.dest])]
      .filter((c) => db.airports.has(c))
      .sort((a, b) => (state.sel.has(b) - state.sel.has(a)) || (db.airports.get(b).deg - db.airports.get(a).deg))
      .slice(0, 160);
    const keep = new Set(want);
    for (const [c, m] of labels) if (!keep.has(c)) { m.remove(); labels.delete(c); }
    const ordered = new Map();
    for (const c of want) {
      const sel = state.sel.has(c);
      if (labels.has(c)) { labels.get(c).getElement().classList.toggle("sel", sel); ordered.set(c, labels.get(c)); continue; }
      const a = db.airports.get(c), el = document.createElement("div");
      el.className = sel ? "lbl sel" : "lbl";
      el.textContent = c;
      ordered.set(c, new maplibregl.Marker({ element: el, anchor: "top", offset: [0, 5] }).setLngLat([a.lo, a.la]).addTo(map));
    }
    labels.clear();
    for (const [c, m] of ordered) labels.set(c, m);
  }
  // Hide labels that would overlap a more important one (the list is already in importance order).
  function cullLabels() {
    const kept = [];
    for (const m of labels.values()) {
      const el = m.getElement();
      el.style.visibility = "";
      const r = el.getBoundingClientRect();
      if (!r.width || kept.some((k) => r.left < k.right + 2 && r.right > k.left - 2 && r.top < k.bottom && r.bottom > k.top)) {
        el.style.visibility = "hidden";
      } else {
        kept.push(r);
      }
    }
  }
  map.on("moveend", cullLabels);
  const refreshAirports = () => { map.getSource("airports")?.setData(airportFC()); refreshLabels(); requestAnimationFrame(cullLabels); };

  let last = 0, raf = 0;
  function tick(t) {
    raf = 0;
    if (reduced || !state.routes.length) return;
    if (!document.hidden && t - last > 33) {
      last = t;
      state.frames++;
      const feats = state.routes.map((r) => {
        const f = (t / r.period + r.phase) % 1, i = f * (r.coords.length - 1), k = Math.floor(i), u = i - k;
        const a = r.coords[k], b = r.coords[Math.min(k + 1, r.coords.length - 1)];
        return { type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u] } };
      });
      map.getSource("planes").setData({ type: "FeatureCollection", features: feats });
    }
    raf = requestAnimationFrame(tick);
  }
  const startAnim = () => { if (!raf && !reduced && state.routes.length) raf = requestAnimationFrame(tick); };
  const stopAnim = () => { if (raf) cancelAnimationFrame(raf); raf = 0; map.getSource("planes")?.setData(EMPTY); };

  function setLines(features, animate) {
    map.getSource("routes").setData({ type: "FeatureCollection", features });
    state.lineCount = features.length;
    stopAnim();
    state.routes = animate && features.length <= 600 ? features.map((f, i) => {
      const c = f.geometry.coordinates;
      const km = c.length * 120;
      return { coords: c, period: 3200 + km * 0.9, phase: (i * 0.137) % 1 };
    }) : [];
    startAnim();
  }

  const handlers = { click: [], hover: [] };
  map.on("click", "airports", (e) => { const c = e.features?.[0]?.properties.code; if (c) handlers.click.forEach((h) => h(c)); });
  map.on("mousemove", "airports", (e) => {
    map.getCanvas().style.cursor = "pointer";
    const c = e.features?.[0]?.properties.code;
    handlers.hover.forEach((h) => h(c, e.point));
  });
  map.on("mouseleave", "airports", () => { map.getCanvas().style.cursor = ""; handlers.hover.forEach((h) => h(null)); });

  const nightTimer = setInterval(() => map.getSource("night")?.setData(nightCaps(new Date())), 60000);

  function applyTheme() {
    const next = themeName();
    if (next === theme) return;
    theme = next; P = PALETTE[theme];
    const q = paint(P);
    const set = (id, props) => Object.entries(props).forEach(([k, v]) => map.getLayer(id) && map.setPaintProperty(id, k, v));
    set("ocean", q.ocean); set("land", q.land); set("borders", q.borders);
    [0, 1, 2, 3].forEach((b) => set(`night-${b}`, q.night));
    set("routes-glow", q.glow); set("routes", q.routes); set("highlight", q.highlight);
    set("airports", q.airports); set("planes", q.planes);
    map.setSky({ "sky-color": P.sky, "horizon-color": P.horizon, "atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 1, 5, 1, 7, 0] });
  }
  new MutationObserver(applyTheme).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme);
  reducedMq.addEventListener("change", () => { reduced = reducedMq.matches; reduced ? stopAnim() : startAnim(); });

  const ready = new Promise((resolve) => map.on("load", () => { refreshAirports(); resolve(); }));

  const api = {
    ready, map,
    showRoutes(origins, dests) {
      const list = Array.isArray(origins) ? origins : [origins];
      state.sel = new Set(list);
      state.dest = new Set(dests.map((d) => d.iata));
      state.dimOthers = true;
      state.selected = list[0];
      const feats = [];
      for (const d of dests) {
        const a = db.airports.get(d.from || list[0]), b = db.airports.get(d.iata);
        if (a && b) feats.push(lineFeature(a, b, d.color || null, `${a.i}-${b.i}`));
      }
      setLines(feats, true);
      refreshAirports();
      api.highlight(null);
    },
    showNetwork(pairs, focus = []) {
      state.sel = new Set(focus);
      state.dest = new Set(pairs.flatMap((p) => [p.a, p.b]));
      state.dimOthers = true;
      state.selected = focus[0] || null;
      const feats = pairs.map((p) => lineFeature(db.airports.get(p.a), db.airports.get(p.b), p.color || null, `${p.a}-${p.b}`));
      setLines(feats, pairs.length <= 300);
      refreshAirports();
    },
    clear() {
      state.sel = new Set(); state.dest = new Set(); state.dimOthers = false; state.selected = null;
      setLines([], false); refreshAirports(); api.highlight(null);
    },
    highlight(a, b) {
      const A = a && db.airports.get(a), B = b && db.airports.get(b);
      map.getSource("highlight")?.setData(A && B ? { type: "FeatureCollection", features: [lineFeature(A, B, null, "h")] } : EMPTY);
    },
    colorAirports(colors) { state.clim = colors; refreshAirports(); },
    setProjection(type) { map.setProjection({ type }); },
    flyTo(iata, zoom) {
      const a = db.airports.get(iata);
      if (a) map.easeTo({ center: [a.lo, a.la], zoom: zoom ?? Math.max(map.getZoom(), 2.2), duration: reduced ? 0 : 900 });
    },
    focus(iata, farthestKm) {
      const a = db.airports.get(iata);
      if (!a) return;
      const z = farthestKm > 9000 ? 1.25 : farthestKm > 5000 ? 1.7 : farthestKm > 2500 ? 2.4 : farthestKm > 1000 ? 3.2 : 4;
      map.easeTo({ center: [a.lo, a.la], zoom: Math.max(0.9, z - (el.clientWidth < 700 ? 0.6 : 0)), duration: reduced ? 0 : 1000 });
    },
    onClick(cb) { handlers.click.push(cb); },
    onHover(cb) { handlers.hover.push(cb); },
    setReducedMotion(v) { reduced = v; v ? stopAnim() : startAnim(); },
    debug() { return { routes: state.lineCount || 0, frames: state.frames, selected: state.selected }; },
    destroy() { clearInterval(nightTimer); stopAnim(); map.remove(); },
  };
  return api;
}
