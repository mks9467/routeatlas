// Filter chips and their popovers.
import { $, html, raw } from "../ui.js";
import { defaultFilters, isDefault } from "../filters.js";
import { DAYS, MONTHS } from "../schedule.js";
import { fmtDist } from "../units.js";
import { ALLIANCE, CONTINENT } from "./common.js";

const FAMILIES = ["Airbus A220", "Airbus A320 family", "Airbus A330/A340", "Airbus A350", "Airbus A380", "Boeing 737", "Boeing 747",
  "Boeing 757", "Boeing 767", "Boeing 777", "Boeing 787", "Embraer E-Jet", "Embraer ERJ", "Bombardier CRJ", "ATR", "Dash 8"];

const pop = () => $("#pop");
let openKey = null, anchorEl = null;

export function closePop() {
  pop().hidden = true;
  openKey = null;
  anchorEl?.setAttribute("aria-expanded", "false");
}

export function openPop(anchor, key, markup, bind) {
  const p = pop();
  p.innerHTML = markup;
  p.hidden = false;
  openKey = key;
  anchorEl = anchor;
  anchor.setAttribute("aria-expanded", "true");
  const r = anchor.getBoundingClientRect(), w = p.offsetWidth, h = p.offsetHeight;
  p.style.left = `${Math.max(12, Math.min(r.left, innerWidth - w - 12))}px`;
  p.style.top = `${r.bottom + 8 + h > innerHeight ? Math.max(12, r.top - h - 8) : r.bottom + 8}px`;
  bind(p);
}

document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !pop().hidden) closePop(); });
document.addEventListener("mousedown", (e) => {
  if (!pop().hidden && !pop().contains(e.target) && !e.target.closest("[data-filter],#unitsbtn")) closePop();
});

function airlinesHere(ctx) {
  const v = ctx.state;
  const origins = v.view === "airport" || v.view === "route" ? ctx.places(v.a) : [];
  const ids = new Set();
  if (origins.length) for (const o of origins) for (const e of ctx.db.byAirport.get(o) || []) e.carriers.forEach((c) => ids.add(c.al));
  else for (const id of ctx.db.airlines.keys()) ids.add(id);
  return [...ids].map((id) => ctx.db.airlines.get(id)).filter(Boolean).sort((a, b) => a.n.localeCompare(b.n));
}

const check = (name, value, checked, label) =>
  html`<label><input type="checkbox" name="${name}" value="${value}" ${raw(checked ? "checked" : "")}> ${label}</label>`;
const radio = (name, value, checked, label) =>
  html`<label><input type="radio" name="${name}" value="${value}" ${raw(checked ? "checked" : "")}> ${label}</label>`;

const PANELS = {
  airlines(ctx, f, st) {
    const mode = st.mode || (f.excl.length && !f.incl.length ? "hide" : "only");
    const chosen = mode === "only" ? f.incl : f.excl;
    const list = airlinesHere(ctx);
    return html`<h4>Airlines</h4>
      <div>${radio("mode", "only", mode === "only", "Show only these")} ${radio("mode", "hide", mode === "hide", "Hide these")}</div>
      <input type="search" placeholder="Find an airline" aria-label="Find an airline" id="alfind">
      <div id="allist">${list.map((l) => html`<span data-name="${l.n.toLowerCase()}">${check("al", l.id, chosen.includes(l.id), `${l.n}${l.iata ? ` (${l.iata})` : ""}`)}</span>`)}</div>
      <div class="actions"><button type="button" data-clear>Clear</button></div>`;
  },
  alliance: (ctx, f) => html`<h4>Alliance</h4>${[["any", "Any"], ["star", ALLIANCE.star], ["oneworld", ALLIANCE.oneworld], ["skyteam", ALLIANCE.skyteam], ["none", "No alliance"]]
    .map(([v, l]) => radio("alliance", v, f.alliance === v, l))}`,
  countries(ctx, f) {
    const names = Object.entries(ctx.db.countries).sort((a, b) => a[1].n.localeCompare(b[1].n));
    return html`<h4>Destination region</h4>${Object.entries(CONTINENT).filter(([k]) => k !== "AN").map(([k, l]) => check("ct", k, f.continents.includes(k), l))}
      <h4 style="margin-top:10px">Destination country</h4><input type="search" placeholder="Find a country" aria-label="Find a country" id="cofind">
      <div id="colist">${names.map(([cc, c]) => html`<span data-name="${c.n.toLowerCase()}">${check("co", cc, f.countries.includes(cc), c.n)}</span>`)}</div>
      <div class="actions"><button type="button" data-clear>Clear</button></div>`;
  },
  duration: (ctx, f) => html`<h4>Flight time</h4>
    <label>At least <output id="dmin">${Math.round(f.dur[0] / 60)}</output> h</label><input type="range" id="durmin" min="0" max="24" step="0.5" value="${f.dur[0] / 60}">
    <label>At most <output id="dmax">${Math.round(f.dur[1] / 60)}</output> h</label><input type="range" id="durmax" min="0" max="24" step="0.5" value="${f.dur[1] / 60}">`,
  distance: (ctx, f) => html`<h4>Distance</h4>
    <label>At least <output id="kmin">${fmtDist(f.dist[0], ctx.units.dist)}</output></label><input type="range" id="distmin" min="0" max="20000" step="250" value="${f.dist[0]}">
    <label>At most <output id="kmax">${fmtDist(f.dist[1], ctx.units.dist)}</output></label><input type="range" id="distmax" min="0" max="20000" step="250" value="${f.dist[1]}">`,
  days: (ctx, f) => html`<h4>Flies on</h4>${DAYS.map((d, i) => check("day", i, f.days.includes(i), d))}
    <p class="note">Uses the days each route was seen flying recently. Routes without schedule data are hidden while this is set.</p>`,
  months: (ctx, f) => html`<h4>Flies in</h4>${MONTHS.map((m, i) => check("month", i + 1, f.months.includes(i + 1), m))}
    <p class="note">Uses the months each route was seen flying over the last year.</p>`,
  aircraft: (ctx, f) => html`<h4>Aircraft</h4>${FAMILIES.map((x) => check("ac", x, f.aircraft.includes(x), x))}`,
  type: (ctx, f) => html`<h4>Route type</h4>${check("st", "year", f.status.year, "Year-round")}${check("st", "seasonal", f.status.seasonal, "Seasonal")}
    ${check("st", "charter", f.status.charter, "Charter")}
    <h4 style="margin-top:10px">Data quality</h4>${check("oo", "1", f.observedOnly, "Include routes only seen in tracking data")}
    ${check("ns", "1", f.notSeen, "Include routes not seen flying recently")}`,
  lowcost: (ctx, f) => html`<h4>Low-cost airlines</h4>${[["any", "Include"], ["only", "Only low-cost"], ["exclude", "No low-cost"]]
    .map(([v, l]) => radio("lowcost", v, f.lowcost === v, l))}`,
  nearby: (ctx) => html`<h4>Nearby airports</h4>${check("nb", "1", ctx.nearby.on, "Include airports near the ones I pick")}
    <label>Within <output id="nbout">${fmtDist(ctx.nearby.km, ctx.units.dist)}</output></label>
    <input type="range" id="nbkm" min="25" max="300" step="25" value="${ctx.nearby.km}">`,
};

const values = (p, name) => [...p.querySelectorAll(`input[name="${name}"]:checked`)].map((i) => i.value);

function bindPanel(ctx, key, p, st) {
  const f = () => structuredClone(ctx.filters);
  const set = (g) => ctx.setFilters(g);
  const filterList = (input, list) => input?.addEventListener("input", () => {
    const q = input.value.toLowerCase();
    list.querySelectorAll("[data-name]").forEach((s) => { s.hidden = !s.dataset.name.includes(q); });
  });
  p.querySelector("[data-clear]")?.addEventListener("click", () => {
    const g = f();
    if (key === "airlines") { g.incl = []; g.excl = []; } else { g.countries = []; g.continents = []; }
    set(g); reopen(ctx, key, st);
  });
  p.addEventListener("input", (e) => {
    const t = e.target, g = f();
    if (key === "airlines" && t.name === "mode") { st.mode = t.value; reopen(ctx, key, st); return; }
    if (key === "airlines" && t.name === "al") {
      const ids = values(p, "al");
      if ((st.mode || (g.excl.length && !g.incl.length ? "hide" : "only")) === "hide") { g.excl = ids; g.incl = []; } else { g.incl = ids; g.excl = []; }
    }
    if (key === "alliance") g.alliance = t.value;
    if (key === "countries") { g.continents = values(p, "ct"); g.countries = values(p, "co"); }
    if (key === "duration") {
      const lo = Number(p.querySelector("#durmin").value) * 60, hi = Number(p.querySelector("#durmax").value) * 60;
      g.dur = [Math.min(lo, hi), Math.max(lo, hi) >= 1440 ? 1440 : Math.max(lo, hi)];
      p.querySelector("#dmin").textContent = Math.round(g.dur[0] / 60); p.querySelector("#dmax").textContent = Math.round(g.dur[1] / 60);
    }
    if (key === "distance") {
      const lo = Number(p.querySelector("#distmin").value), hi = Number(p.querySelector("#distmax").value);
      g.dist = [Math.min(lo, hi), Math.max(lo, hi)];
      p.querySelector("#kmin").textContent = fmtDist(g.dist[0], ctx.units.dist); p.querySelector("#kmax").textContent = fmtDist(g.dist[1], ctx.units.dist);
    }
    if (key === "days") g.days = values(p, "day").map(Number);
    if (key === "months") g.months = values(p, "month").map(Number);
    if (key === "aircraft") g.aircraft = values(p, "ac");
    if (key === "type") {
      const s = values(p, "st");
      g.status = { year: s.includes("year"), seasonal: s.includes("seasonal"), charter: s.includes("charter") };
      g.observedOnly = values(p, "oo").length > 0; g.notSeen = values(p, "ns").length > 0;
    }
    if (key === "lowcost") g.lowcost = t.value;
    if (key === "nearby") {
      const km = Number(p.querySelector("#nbkm").value);
      p.querySelector("#nbout").textContent = fmtDist(km, ctx.units.dist);
      ctx.setNearby({ on: values(p, "nb").length > 0, km });
      return;
    }
    set(g);
  });
  filterList(p.querySelector("#alfind"), p.querySelector("#allist"));
  filterList(p.querySelector("#cofind"), p.querySelector("#colist"));
}

function reopen(ctx, key, st) {
  const anchor = document.querySelector(`#filterbar [data-filter="${key}"]`);
  if (anchor) openPop(anchor, key, PANELS[key](ctx, ctx.filters, st).s, (p) => bindPanel(ctx, key, p, st));
}

function chips(ctx) {
  const f = ctx.filters, d = defaultFilters();
  const n = (x) => (x ? ` · ${x}` : "");
  return [
    ["airlines", `Airlines${n(f.incl.length || f.excl.length)}`, f.incl.length || f.excl.length],
    ["alliance", f.alliance === "any" ? "Alliance" : f.alliance === "none" ? "No alliance" : ALLIANCE[f.alliance], f.alliance !== "any"],
    ["countries", `Countries${n(f.countries.length + f.continents.length)}`, f.countries.length || f.continents.length],
    ["duration", f.dur[0] !== d.dur[0] || f.dur[1] !== d.dur[1] ? `${Math.round(f.dur[0] / 60)}–${Math.round(f.dur[1] / 60)} h` : "Flight time", f.dur[0] !== d.dur[0] || f.dur[1] !== d.dur[1]],
    ["distance", "Distance", f.dist[0] !== d.dist[0] || f.dist[1] !== d.dist[1]],
    ["days", f.days.length ? f.days.map((i) => DAYS[i]).join(", ") : "Days", f.days.length],
    ["months", f.months.length ? f.months.map((i) => MONTHS[i - 1]).join(", ") : "Months", f.months.length],
    ["aircraft", `Aircraft${n(f.aircraft.length)}`, f.aircraft.length],
    ["type", "Route type", !f.status.year || !f.status.seasonal || !f.status.charter || !f.observedOnly || !f.notSeen],
    ["lowcost", f.lowcost === "only" ? "Low-cost only" : f.lowcost === "exclude" ? "No low-cost" : "Low-cost", f.lowcost !== "any"],
    ["nearby", ctx.nearby.on ? `Nearby · ${fmtDist(ctx.nearby.km, ctx.units.dist)}` : "Nearby airports", ctx.nearby.on],
  ];
}

export function initFilterbar(ctx) {
  const bar = $("#filterbar");
  const states = {};
  bar.addEventListener("click", (e) => {
    const b = e.target.closest("[data-filter]");
    if (!b) return;
    const key = b.dataset.filter;
    if (key === "reset") { closePop(); ctx.setFilters(defaultFilters()); if (ctx.nearby.on) ctx.setNearby({ ...ctx.nearby, on: false }); return; }
    if (openKey === key) { closePop(); return; }
    states[key] = states[key] || {};
    openPop(b, key, PANELS[key](ctx, ctx.filters, states[key]).s, (p) => bindPanel(ctx, key, p, states[key]));
  });
  ctx.syncFilterbar = () => {
    bar.innerHTML = chips(ctx).map(([key, label, active]) =>
      html`<button type="button" class="chip ${active ? "active" : ""}" data-filter="${key}" aria-haspopup="true"
        aria-expanded="${openKey === key}">${label}</button>`.s).join("") +
      (isDefault(ctx.filters) && !ctx.nearby.on ? "" : html`<button type="button" class="chip ghost" data-filter="reset">Reset</button>`.s);
    if (openKey) anchorEl = bar.querySelector(`[data-filter="${openKey}"]`) || anchorEl;
  };
}
