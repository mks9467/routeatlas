// An airport (or metro area): its nonstop destinations, airlines and details.
import { html, raw, on } from "../ui.js";
import { defaultFilters, filterDestinations, isDefault } from "../filters.js";
import { fmtDist, fmtDur, fmtTemp } from "../units.js";
import { nearby } from "../nearby.js";
import { loadClimate } from "../data.js";
import { chip, dayStrip, localTime, dateText, mount, plural, CONTINENT } from "./common.js";
import { networkTitle } from "./home.js";

const SORTS = { name: "Name", country: "Country", dist: "Distance", dur: "Flight time", airlines: "Airlines", freq: "Flights per week" };

export async function render(el, ctx, v) {
  const { db, globe } = ctx;
  const origins = ctx.places(v.a);
  if (!origins.length) {
    mount(el, html`<p class="empty">No airport with code ${v.a.replace("m:", "")} has direct flights in this dataset.</p>`.s);
    globe.clear();
    return;
  }
  const scheds = Object.fromEntries(await Promise.all(origins.map(async (o) => [o, await ctx.sched(o)])));
  if (!ctx.isCurrent()) return;
  const rows = [];
  for (const o of origins) {
    for (const e of filterDestinations(db, o, ctx.filters, scheds[o])) {
      if (origins.includes(e.dest)) continue;
      const stats = scheds[o]?.[e.dest]?.["*"];
      rows.push({ ...e, from: o, a: db.airports.get(e.dest), stats, t: e.route.a === o ? e.route.t[0] : e.route.t[1] });
    }
  }
  sortRows(rows, ctx.ui.sort, db);
  const main = db.airports.get(origins[0]);
  const isArea = v.a.startsWith("m:") || origins.length > 1;
  const total = origins.reduce((n, o) => n + (db.byAirport.get(o)?.length || 0), 0);
  const farthest = Math.max(0, ...rows.map((r) => r.route.d));
  globe.showRoutes(origins, rows.map((r) => ({ iata: r.dest, from: r.from })));
  if (ctx.lastFocus !== v.a) { globe.focus(origins[0], farthest); ctx.lastFocus = v.a; }

  const title = isArea ? ctx.placeLabel(v.a) : main.n;
  const sub = isArea ? origins.join(" · ") : `${main.m ? main.m + ", " : ""}${db.countries[main.cc]?.n || main.cc} · ${localTime(main.tz, ctx.units.h12)} local time`;
  const filtered = !isDefault(ctx.filters);
  const tab = ctx.ui.tab;
  const node = mount(el, html`
    <div class="hero"><span class="big code">${isArea ? v.a.replace("m:", "") : main.i}</span><h1>${title}</h1></div>
    <p class="sub">${sub}</p>
    <div class="stats">
      <div class="stat"><b>${rows.length}</b><span>${filtered ? `of ${total} destinations (filtered)` : "nonstop destinations"}</span></div>
      <div class="stat"><b>${new Set(rows.flatMap((r) => r.carriers.map((c) => c.al))).size}</b><span>airlines</span></div>
      <div class="stat"><b>${new Set(rows.map((r) => r.a?.cc)).size}</b><span>countries</span></div>
    </div>
    ${filtered ? html`<p class="note">Only flights that match the filters are shown.
      <a href="#" data-network>${networkLink(db, ctx.filters)}</a></p>` : ""}
    <div class="tabs" role="tablist">
      ${[["dest", "Destinations"], ["airlines", "Airlines"], ["about", "About"]].map(([k, label]) =>
        html`<button role="tab" data-tab="${k}" aria-selected="${tab === k}">${label}</button>`)}
    </div>
    ${raw(tab === "airlines" ? airlinesTab(ctx, rows) : tab === "about" ? aboutTab(ctx, origins, isArea) : destTab(ctx, rows, isArea))}`.s);

  on(node, "click", "[data-tab]", (e, b) => { ctx.ui.tab = b.dataset.tab; ctx.render(); });
  bindRows(node, ctx, v);
  if (tab === "about" && !isArea) fillClimate(node, ctx, main.i);
}

// The way back to the whole network the filters pick (drawn by the start view).
function networkLink(db, f) {
  const named = f.incl.length === 1 || (f.alliance !== "any" && f.alliance !== "none");
  return named ? `See every ${networkTitle(db, f)} route on the globe` : "See every route that matches the filters";
}

function sortRows(rows, sort, db) {
  const name = (r) => r.a?.m || r.a?.n || r.dest;
  const by = {
    name: (x, y) => name(x).localeCompare(name(y)),
    country: (x, y) => (db.countries[x.a?.cc]?.n || "").localeCompare(db.countries[y.a?.cc]?.n || "") || name(x).localeCompare(name(y)),
    dist: (x, y) => x.route.d - y.route.d,
    dur: (x, y) => x.t - y.t,
    airlines: (x, y) => y.carriers.length - x.carriers.length || name(x).localeCompare(name(y)),
    freq: (x, y) => (y.stats?.fw || 0) - (x.stats?.fw || 0) || name(x).localeCompare(name(y)),
  };
  rows.sort(by[sort] || by.name);
}

function destTab(ctx, rows, isArea) {
  const { db, units } = ctx;
  if (!rows.length) return html`<p class="empty">No destinations match the current filters. <button class="chip" data-reset>Reset filters</button></p>`.s;
  return html`
    <div class="toolbar"><span>Sorted by</span>
      <select id="sort" aria-label="Sort destinations">${Object.entries(SORTS).map(([k, label]) =>
        html`<option value="${k}" ${raw(ctx.ui.sort === k ? "selected" : "")}>${label}</option>`)}</select></div>
    <div class="list">${rows.map((r) => html`
      <button class="row" data-dest="${r.dest}" data-from="${r.from}">
        <span class="code">${r.dest}</span>
        <span class="name">${r.a?.m || r.a?.n || r.dest}${isArea ? html` <span class="muted">from ${r.from}</span>` : ""}</span>
        <span class="right">${fmtDist(r.route.d, units.dist)}<br>${fmtDur(r.t)}</span>
        <span class="meta">${r.carriers.map((c) => chip(db, c.al))}
          ${r.stats ? html`${dayStrip(r.stats.cd)}<span>${r.stats.fw ? `${r.stats.fw}/wk` : ""}</span>` : ""}
          ${r.carriers.every((c) => c.f & 1) ? html`<span class="badge">Seasonal</span>` : ""}</span>
      </button>`)}</div>`.s;
}

function airlinesTab(ctx, rows) {
  const { db } = ctx;
  const counts = new Map();
  for (const r of rows) for (const c of r.carriers) counts.set(c.al, (counts.get(c.al) || 0) + 1);
  const list = [...counts].sort((a, b) => b[1] - a[1]);
  if (!list.length) return html`<p class="empty">No airlines match the current filters.</p>`.s;
  return html`<div class="list">${list.map(([id, n]) => {
    const l = db.airlines.get(id);
    return html`<button class="row" data-airline="${id}"><span>${chip(db, id)}</span><span class="name">${l?.n || id}</span>
      <span class="right">${n} ${n === 1 ? "route" : "routes"}</span></button>`;
  })}</div>`.s;
}

function aboutTab(ctx, origins, isArea) {
  const { db, units } = ctx;
  if (isArea) {
    return html`<div class="list">${origins.map((o) => {
      const a = db.airports.get(o);
      return html`<button class="row" data-goto="${o}"><span class="code">${o}</span><span class="name">${a.n}</span>
        <span class="right">${plural(db.byAirport.get(o)?.length || 0, "destination")}</span></button>`;
    })}</div>`.s;
  }
  const a = db.airports.get(origins[0]);
  const near = nearby(db, a.i, ctx.nearby.km).filter((x) => db.byAirport.has(x.iata)).slice(0, 12);
  const longest = [...(db.byAirport.get(a.i) || [])].sort((x, y) => y.route.d - x.route.d);
  return html`
    <dl class="kv">
      <dt>Codes</dt><dd>${a.i}${a.c ? ` · ${a.c}` : ""}</dd>
      <dt>Location</dt><dd>${a.m ? a.m + ", " : ""}${db.countries[a.cc]?.n || a.cc} · ${CONTINENT[a.ct] || ""}</dd>
      <dt>Time zone</dt><dd>${a.tz || "—"}</dd>
      <dt>Elevation</dt><dd>${a.el != null ? (units.dist === "mi" ? `${a.el.toLocaleString("en-US")} ft` : `${Math.round(a.el * 0.3048).toLocaleString("en-US")} m`) : "—"}</dd>
      ${longest.length ? html`<dt>Longest</dt><dd>${longest[0].dest} · ${fmtDist(longest[0].route.d, units.dist)}</dd>
        <dt>Shortest</dt><dd>${longest[longest.length - 1].dest} · ${fmtDist(longest[longest.length - 1].route.d, units.dist)}</dd>` : ""}
    </dl>
    <div class="section"><h2>Climate (average high, by month)</h2><div id="climate-bars" class="muted">Loading climate…</div></div>
    <div class="section"><h2>Nearby airports within ${ctx.nearby.km} km</h2>
      ${near.length ? html`<div class="list">${near.map((x) => html`<button class="row" data-goto="${x.iata}"><span class="code">${x.iata}</span>
        <span class="name">${db.airports.get(x.iata)?.n}</span><span class="right">${fmtDist(x.km, units.dist)}</span></button>`)}</div>`
        : html`<p class="muted">None with direct flights.</p>`}</div>
    <p class="note">Route list from the Wikipedia article “${a.w || a.n}”${a.we ? `, last edited ${dateText(a.we)}` : ""}.
      ${a.w ? html`<a href="https://en.wikipedia.org/wiki/${raw(encodeURIComponent(a.w.replace(/ /g, "_")))}" target="_blank" rel="noopener">Correct it on Wikipedia</a>` : ""}</p>`.s;
}

async function fillClimate(el, ctx, code) {
  const clim = await loadClimate(ctx.db);
  const box = el.querySelector("#climate-bars");
  if (!box) return;
  const v = clim[code];
  if (!v) { box.textContent = "No climate data for this airport."; return; }
  const highs = Array.from({ length: 12 }, (_, i) => v[i * 4]);
  const lo = Math.min(...highs, 0), hi = Math.max(...highs, 1);
  box.className = "bars";
  box.innerHTML = html`${highs.map((t, i) => html`<div title="${fmtTemp(t, ctx.units.temp)}"><em>${fmtTemp(t, ctx.units.temp)}</em>
    <span style="height:${raw(String(Math.round(8 + ((t - lo) / (hi - lo || 1)) * 60)))}%"></span>${"JFMAMJJASOND"[i]}</div>`)}`.s;
}

function bindRows(el, ctx, v) {
  on(el, "click", ".row[data-dest]", (e, b) => ctx.go({ view: "route", a: v.a.startsWith("m:") ? v.a : b.dataset.from, b: b.dataset.dest }));
  on(el, "click", ".row[data-airline]", (e, b) => ctx.go({ view: "airline", id: b.dataset.airline }));
  on(el, "click", ".row[data-goto]", (e, b) => ctx.go({ view: "airport", a: b.dataset.goto }));
  on(el, "click", "[data-reset]", () => ctx.setFilters(defaultFilters()));
  on(el, "mouseover", ".row[data-dest]", (e, b) => ctx.globe.highlight(b.dataset.from, b.dataset.dest));
  el.querySelector(".list")?.addEventListener("mouseleave", () => ctx.globe.highlight(null));
  el.querySelector("#sort")?.addEventListener("change", (e) => { ctx.ui.sort = e.target.value; ctx.render(); });
}
