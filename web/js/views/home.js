// Start view: what this is, the busiest airports, and when the data was refreshed. With filters set, it shows
// instead every route in the dataset that the filters let through (a whole airline or alliance, say).
import { html, on } from "../ui.js";
import { defaultFilters, filterNetwork, isDefault } from "../filters.js";
import { loadAllSchedules } from "../data.js";
import { haversineKm } from "../geo.js";
import { toHash } from "../router.js";
import { airlineCode, chip, dateText, mount, plural, ALLIANCE } from "./common.js";

export function render(el, ctx) {
  if (!isDefault(ctx.filters)) return network(el, ctx);
  const { db, globe } = ctx;
  globe.clear();
  ctx.lastFocus = null;
  const top = [...db.airports.values()].filter((a) => a.deg > 0).sort((a, b) => b.deg - a.deg).slice(0, 12);
  const node = mount(el, html`
    <div class="hero"><h1 style="font-size:28px">Every direct flight, on one globe</h1></div>
    <p class="sub">Pick an airport on the globe or search above to see where you can fly nonstop, which airlines fly it,
      and on which days and months. Pick an airline or alliance in the filters to see every route it flies.</p>
    <div class="stats">
      <div class="stat"><b>${db.airports.size.toLocaleString("en-US")}</b><span>airports</span></div>
      <div class="stat"><b>${db.routes.length.toLocaleString("en-US")}</b><span>routes</span></div>
      <div class="stat"><b>${db.airlines.size.toLocaleString("en-US")}</b><span>airlines</span></div>
    </div>
    <div class="section"><h2>Busiest airports by destinations</h2>
      <div class="list">${top.map((a) => html`<button class="row" data-goto="${a.i}"><span class="code">${a.i}</span>
        <span class="name">${a.m || a.n}</span><span class="right">${plural(a.deg, "destination")}</span></button>`)}</div></div>
    <p class="note">Data updated ${dateText(db.meta.built?.slice(0, 10))} · next update ${dateText(db.meta.next)}.
      <a href="#updates">What changed</a> · <a href="#credits">Sources</a></p>`.s);
  on(node, "click", "[data-goto]", (e, b) => ctx.go({ view: "airport", a: b.dataset.goto }));
}

// What the filters pick, in a few words: an airline's or alliance's name where that is what they pick.
export function networkTitle(db, f) {
  if (f.incl.length === 1) return db.airlines.get(f.incl[0])?.n || f.incl[0];
  if (f.incl.length > 1) return `${f.incl.length} airlines`;
  if (f.alliance === "none") return "Airlines in no alliance";
  if (f.alliance !== "any") return ALLIANCE[f.alliance] || f.alliance;
  if (f.lowcost === "only") return "Low-cost airlines";
  return "Routes matching your filters";
}

const stat = (n, word, many) => html`<div class="stat"><b>${n.toLocaleString("en-US")}</b> <span>${n === 1 ? word : many || `${word}s`}</span></div>`;

async function network(el, ctx) {
  const { db, globe } = ctx;
  const f = ctx.filters;
  let schedOf;
  if (f.days.length || f.months.length || f.aircraft.length) {
    mount(el, html`<p class="loading">Loading the schedules of every airport…</p>`.s);
    schedOf = await loadAllSchedules(db);
    if (!ctx.isCurrent()) return;
  }
  const list = filterNetwork(db, f, schedOf);
  const perAirport = new Map(), perAirline = new Map();
  for (const { route, carriers } of list) {
    for (const c of [route.a, route.b]) perAirport.set(c, (perAirport.get(c) || 0) + 1);
    for (const c of carriers) perAirline.set(c.al, (perAirline.get(c.al) || 0) + 1);
  }
  const deg = (c) => db.airports.get(c)?.deg || 0;
  const name = (id) => db.airlines.get(id)?.n || id;
  const hubs = [...perAirport].sort((x, y) => y[1] - x[1] || deg(y[0]) - deg(x[0]) || x[0].localeCompare(y[0]));
  const airlines = [...perAirline].sort((x, y) => y[1] - x[1] || name(x[0]).localeCompare(name(y[0])));
  const countries = new Set(hubs.map(([c]) => db.airports.get(c)?.cc));

  globe.showNetwork(list.map(({ route }) => ({ a: route.a, b: route.b })));
  if (hubs.length && ctx.lastFocus !== `net-${hubs[0][0]}`) {
    // Centre on the busiest airport, zoomed out far enough to take in most of the network.
    const h = db.airports.get(hubs[0][0]);
    const km = hubs.map(([c]) => db.airports.get(c)).map((a) => haversineKm(h.la, h.lo, a.la, a.lo)).sort((x, y) => x - y);
    globe.focus(h.i, km[Math.floor((km.length - 1) * 0.9)]);
    ctx.lastFocus = `net-${hubs[0][0]}`;
  }

  const title = networkTitle(db, f);
  const one = f.incl.length === 1 && db.airlines.get(f.incl[0]);
  const node = mount(el, html`
    <div class="hero">${one ? html`<span class="big code">${airlineCode(one)}</span>` : ""}<h1>${title}</h1></div>
    <p class="sub">Every route that matches the filters above. Pick an airport to see its routes.</p>
    <div class="stats">${stat(list.length, "route")}${stat(hubs.length, "airport")}${stat(countries.size, "country", "countries")}</div>
    ${list.length ? "" : html`<p class="empty">No routes match these filters.</p>`}
    <div class="links">${one ? html`<a href="${toHash({ view: "airline", id: one.id })}">Airline page</a>` : ""}
      <button type="button" class="chip" data-reset>Reset filters</button></div>
    ${airlines.length > 1 ? html`<div class="section"><h2>Airlines by number of routes</h2><div class="list">${airlines.slice(0, 200).map(([id, n]) =>
      html`<button class="row" data-airline="${id}"><span>${chip(db, id)}</span><span class="name">${name(id)}</span>
        <span class="right">${plural(n, "route")}</span></button>`)}</div></div>` : ""}
    ${hubs.length ? html`<div class="section"><h2>Airports by number of routes</h2><div class="list">${hubs.slice(0, 200).map(([c, n]) =>
      html`<button class="row" data-goto="${c}"><span class="code">${c}</span><span class="name">${db.airports.get(c)?.m || db.airports.get(c)?.n || c}</span>
        <span class="right">${plural(n, "route")}</span></button>`)}</div></div>` : ""}`.s);
  on(node, "click", "[data-goto]", (e, b) => ctx.go({ view: "airport", a: b.dataset.goto }));
  on(node, "click", "[data-airline]", (e, b) => ctx.go({ view: "airline", id: b.dataset.airline }));
  on(node, "click", "[data-reset]", () => ctx.setFilters(defaultFilters()));
}
