// Boot and app context: data, globe, URL state, filters, units, and view rendering.
import { loadCore, loadSchedules, routeBetween } from "./data.js";
import { createGlobe } from "./globe.js";
import { buildIndex } from "./search.js";
import { area } from "./nearby.js";
import { parse as parseFilters, sanitize, serialize } from "./filters.js";
import { defaultUnits, fmtDist, fmtDur } from "./units.js";
import { parse, toHash } from "./router.js";
import { $, esc, store } from "./ui.js";
import * as home from "./views/home.js";
import * as airport from "./views/airport.js";
import * as route from "./views/route.js";
import * as airline from "./views/airline.js";
import * as country from "./views/country.js";
import * as updates from "./views/updates.js";
import * as credits from "./views/credits.js";
import * as climate from "./views/climate.js";
import { initSearch } from "./views/searchbox.js";
import { initFilterbar } from "./views/filterbar.js";
import { plural } from "./views/common.js";
import { initUnits } from "./views/unitsmenu.js";

const VIEWS = { home, airport, route, airline, country, updates, credits, climate };
const progress = $("#progress");
const onPages = /\.github\.io$/.test(location.hostname);

async function boot() {
  if (!window.maplibregl || !window.topojson) {
    throw new Error("RouteAtlas couldn't load the map library. Check your internet connection and reload the page.");
  }
  const [db, world] = await Promise.all([
    loadCore(undefined, (n) => { progress.textContent = `${(n / 1048576).toFixed(1)} MB`; }),
    fetch("data/world.json").then((r) => r.json()),
  ]);
  const globe = createGlobe($("#map"), db, world, $("#legend"));
  const saved = onPages && location.search ? parseFilters(location.search.slice(1)) : store("filters");
  const ctx = {
    db, globe, idx: buildIndex(db),
    filters: sanitize(saved),
    units: { ...defaultUnits(navigator.language), ...(store("units") || {}) },
    nearby: { on: false, km: 100, ...(store("nearby") || {}) },
    ui: { tab: "dest", sort: "name" },
    state: parse(location.hash),
    viewEl: $("#view"),
    go(s) {
      const h = typeof s === "string" ? s : toHash(s);
      if (h === (location.hash || "")) { ctx.state = parse(h); ctx.render(); return; }
      if (h) { location.hash = h; return; }
      history.pushState(null, "", location.pathname + location.search);
      ctx.state = { view: "home" };
      ctx.render();
    },
    setFilters(f) {
      ctx.filters = f;
      store("filters", f);
      if (onPages) history.replaceState(null, "", `${location.pathname}${serialize(f) ? "?" + serialize(f) : ""}${location.hash}`);
      ctx.render();
    },
    setUnits(u) { ctx.units = u; store("units", u); ctx.render(); },
    setNearby(n) { ctx.nearby = n; store("nearby", n); ctx.render(); },
    places(code, expand = true) {
      if (!code) return [];
      if (code.startsWith("m:")) return (db.metros[code.slice(2)]?.a || []).filter((c) => db.airports.has(c));
      if (!db.airports.has(code)) return [];
      return expand && ctx.nearby.on ? area(db, code, ctx.nearby.km).filter((c) => db.byAirport.has(c)) : [code];
    },
    placeLabel(code) {
      if (code?.startsWith("m:")) return `${db.metros[code.slice(2)]?.n || code.slice(2)} (all airports)`;
      const a = db.airports.get(code);
      return a ? `${a.i} · ${a.m || a.n}` : code || "";
    },
    sched: (code) => loadSchedules(db, code),
    render: () => render(ctx),
  };
  window.__ra = { map: globe.map, api: globe, db, ctx, dests: (c) => (db.byAirport.get(c) || []).map((x) => ({ iata: x.dest })) };

  initSearch(ctx);
  initFilterbar(ctx);
  initUnits(ctx);
  wireMap(ctx);
  wireSheet();
  addEventListener("hashchange", () => { ctx.state = parse(location.hash); render(ctx); });
  addEventListener("resize", () => padMap(globe));
  $("#projbtn").addEventListener("click", (e) => {
    const flat = e.currentTarget.textContent === "Flat map";
    globe.setProjection(flat ? "mercator" : "globe");
    e.currentTarget.textContent = flat ? "Globe" : "Flat map";
  });
  await globe.ready;
  padMap(globe);
  await render(ctx);
  $("#loading")?.setAttribute("hidden", "");
  document.documentElement.dataset.ready = "1";
}

let renderSeq = 0;
async function render(ctx) {
  const seq = ++renderSeq;
  const v = ctx.state;
  const view = VIEWS[v.view] || home;
  if (ctx.onLeave && v.view !== ctx.currentView) { ctx.onLeave(); ctx.onLeave = null; }
  if ((v.view === "airport" || v.view === "route") && v.a) ctx.lastOrigin = v.a;
  ctx.currentView = v.view;
  ctx.isCurrent = () => seq === renderSeq;
  document.querySelectorAll(".nav a").forEach((a) => a.toggleAttribute("aria-current", a.getAttribute("href") === location.hash));
  try {
    await view.render(ctx.viewEl, ctx, v);
  } catch (e) {
    console.warn(e);
    ctx.viewEl.innerHTML = `<p class="empty">Something went wrong showing this view: ${esc(e.message)}</p>`;
  }
  if (seq === renderSeq) {
    ctx.viewEl.dataset.view = v.view;
    ctx.syncSearch?.();
    ctx.syncFilterbar?.();
  }
}

function padMap(globe) {
  const phone = innerWidth <= 900;
  globe.map.setPadding(phone ? { top: 90, bottom: Math.round(innerHeight * 0.46), left: 0, right: 0 }
    : { top: 110, bottom: 0, left: 430, right: 0 });
}

function wireMap(ctx) {
  const { db, globe } = ctx;
  const tip = $("#tip");
  const originOf = () => (ctx.state.view === "airport" || ctx.state.view === "route" ? ctx.state.a : null);
  globe.onClick((code) => {
    const origin = originOf();
    const from = origin ? ctx.places(origin) : [];
    if (from.length && !from.includes(code) && from.some((o) => routeBetween(db, o, code))) ctx.go({ view: "route", a: origin, b: code });
    else ctx.go({ view: "airport", a: code });
  });
  globe.onHover((code, point) => {
    if (!code) { tip.hidden = true; return; }
    const a = db.airports.get(code);
    const origin = originOf();
    const o = origin && ctx.places(origin).find((x) => routeBetween(db, x, code));
    let extra = ` · ${plural(a?.deg || 0, "destination")}`;
    if (o && o !== code) {
      const r = routeBetween(db, o, code);
      extra = ` · ${fmtDist(r.d, ctx.units.dist)} · ${fmtDur(r.a === o ? r.t[0] : r.t[1])}`;
    }
    tip.innerHTML = `<b class="code">${esc(code)}</b> ${esc(a?.m || a?.n || "")}${esc(extra)}`;
    tip.style.left = `${point.x + 14}px`;
    tip.style.top = `${point.y + 14}px`;
    tip.hidden = false;
  });
}

function wireSheet() {
  const panel = $("#panel");
  $("#handle").addEventListener("click", () => {
    if (panel.classList.contains("expanded")) { panel.classList.remove("expanded"); panel.classList.add("collapsed"); }
    else if (panel.classList.contains("collapsed")) panel.classList.remove("collapsed");
    else panel.classList.add("expanded");
  });
}

boot().catch((e) => {
  const el = $("#loading");
  if (el) { el.hidden = false; el.textContent = /map library/.test(e.message) ? e.message : `Could not start: ${e.message}`; }
  throw e;
});
