// Climate explorer: where is it warm (or dry, or sunny) in a given month?
import { html, raw, on } from "../ui.js";
import { loadClimate, routeBetween } from "../data.js";
import { color, matches, monthOf } from "../climate.js";
import { fmtTemp } from "../units.js";
import { MONTHS } from "../schedule.js";
import { mount } from "./common.js";

const METRICS = { hi: "Average high", lo: "Average low", pr: "Rainfall", cl: "Cloud cover" };
const toC = (v, u) => (u === "F" ? ((v - 32) * 5) / 9 : v);
const fromC = (c, u) => Math.round(u === "F" ? c * 9 / 5 + 32 : c);

export async function render(el, ctx) {
  const { db, units } = ctx;
  const s = (ctx.ui.climate ||= { month: new Date().getMonth() + 1, metric: "hi", hi: [24, 32], pr: null, cl: null, scope: "world", origin: null });
  if (!s.origin && ctx.lastOrigin) s.origin = ctx.lastOrigin;
  const clim = await loadClimate(db);
  if (!ctx.isCurrent()) return;
  const node = mount(el, html`
    <div class="hero"><h1 style="font-size:28px">Climate explorer</h1></div>
    <p class="sub">Find places with the weather you want, worldwide or among nonstop destinations. Monthly averages, 2001–2025.</p>
    <div class="card">
      <dl class="kv" style="align-items:center">
        <dt><label for="cmonth">Month</label></dt><dd><select id="cmonth">${MONTHS.map((m, i) => html`<option value="${i + 1}" ${raw(s.month === i + 1 ? "selected" : "")}>${m}</option>`)}</select></dd>
        <dt><label for="cmetric">Colour by</label></dt><dd><select id="cmetric">${Object.entries(METRICS).map(([k, l]) => html`<option value="${k}" ${raw(s.metric === k ? "selected" : "")}>${l}</option>`)}</select></dd>
        <dt>Average high</dt><dd><input id="hmin" type="number" inputmode="numeric" aria-label="Lowest average high" value="${s.hi ? fromC(s.hi[0], units.temp) : ""}" style="width:5em">
          to <input id="hmax" type="number" inputmode="numeric" aria-label="Highest average high" value="${s.hi ? fromC(s.hi[1], units.temp) : ""}" style="width:5em"> °${units.temp}</dd>
        <dt><label for="prmax">Rain at most</label></dt><dd><input id="prmax" type="number" inputmode="numeric" value="${s.pr ? s.pr[1] : ""}" placeholder="any" style="width:6em"> mm a month</dd>
        <dt><label for="clmax">Cloud at most</label></dt><dd><input id="clmax" type="number" inputmode="numeric" value="${s.cl ? s.cl[1] : ""}" placeholder="any" style="width:6em"> %</dd>
        <dt><label for="cscope">Where</label></dt><dd><select id="cscope"><option value="world" ${raw(s.scope === "world" ? "selected" : "")}>Worldwide</option>
          <option value="from" ${raw(s.scope === "from" ? "selected" : "")}>Nonstop from</option></select>
          <input id="corigin" aria-label="Departure airport code" value="${s.origin && !s.origin.startsWith("m:") ? s.origin : ""}" placeholder="LHR" maxlength="3" style="width:4.5em;text-transform:uppercase"></dd>
      </dl>
    </div>
    <p class="note" id="cresult"></p>
    <div class="list" id="clist"></div>`.s);

  const num = (id) => { const v = node.querySelector(id).value; return v === "" ? null : Number(v); };
  const read = () => {
    s.month = Number(node.querySelector("#cmonth").value);
    s.metric = node.querySelector("#cmetric").value;
    const lo = num("#hmin"), hi = num("#hmax");
    s.hi = lo == null && hi == null ? null : [toC(lo ?? -99, units.temp), toC(hi ?? 99, units.temp)];
    const pr = num("#prmax"), cl = num("#clmax");
    s.pr = pr == null ? null : [0, pr];
    s.cl = cl == null ? null : [0, cl];
    s.scope = node.querySelector("#cscope").value;
    const o = node.querySelector("#corigin").value.trim().toUpperCase();
    if (o.length === 3) s.origin = o;
    refresh(node, ctx, s, clim);
  };
  node.querySelectorAll("select").forEach((x) => x.addEventListener("change", read));
  node.querySelectorAll("input").forEach((x) => {
    x.addEventListener("change", read);
    x.addEventListener("keydown", (e) => { if (e.key === "Enter") read(); });
  });
  on(node, "click", "[data-goto]", (e, b) => ctx.go({ view: "airport", a: b.dataset.goto }));
  refresh(node, ctx, s, clim);
}

function refresh(node, ctx, s, clim) {
  const { db, globe, units } = ctx;
  const origins = s.scope === "from" && s.origin ? ctx.places(s.origin, false) : [];
  const pool = s.scope === "from" ? [...new Set(origins.flatMap((o) => (db.byAirport.get(o) || []).map((e) => e.dest)))] : [...db.airports.keys()];
  const hits = [];
  for (const code of pool) {
    const rec = monthOf(clim, code, s.month);
    if (matches(rec, { hi: s.hi, pr: s.pr, cl: s.cl })) hits.push({ code, rec, a: db.airports.get(code) });
  }
  hits.sort((x, y) => (s.metric === "pr" || s.metric === "cl" ? x.rec[s.metric] - y.rec[s.metric] : y.rec[s.metric] - x.rec[s.metric]));
  const colors = new Map(hits.map((h) => [h.code, color(s.metric, h.rec[s.metric])]));
  if (origins.length) globe.showRoutes(origins, hits.filter((h) => origins.some((o) => routeBetween(db, o, h.code))).map((h) => ({ iata: h.code })));
  else globe.clear();
  globe.colorAirports(colors);
  ctx.onLeave = () => globe.colorAirports(null);
  const value = (h) => (s.metric === "hi" || s.metric === "lo" ? fmtTemp(h.rec[s.metric], units.temp)
    : s.metric === "pr" ? `${h.rec.pr} mm` : `${h.rec.cl}% cloud`);
  node.querySelector("#cresult").textContent = `${hits.length} ${hits.length === 1 ? "place matches" : "places match"} in ${MONTHS[s.month - 1]}${
    s.scope === "from" && s.origin ? ` among nonstop destinations from ${s.origin}` : ""}.`;
  node.querySelector("#clist").innerHTML = html`${hits.slice(0, 250).map((h) => html`<button class="row" data-goto="${h.code}" data-value="${h.rec[s.metric]}">
      <span class="code">${h.code}</span><span class="name">${h.a?.m || h.a?.n || h.code}</span>
      <span class="right"><b>${value(h)}</b></span>
      <span class="meta"><span class="dot" style="background:${raw(colors.get(h.code))}"></span>${db.countries[h.a?.cc]?.n || ""} ·
        ${fmtTemp(h.rec.hi, units.temp)} / ${fmtTemp(h.rec.lo, units.temp)} · ${h.rec.pr} mm · ${h.rec.cl}% cloud</span></button>`)}`.s;
}
