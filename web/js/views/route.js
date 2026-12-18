// A direct route between two places: who flies it, on which weekdays and in which months.
import { html, raw, on, safeUrl } from "../ui.js";
import { routeBetween } from "../data.js";
import { carrierPasses } from "../filters.js";
import { nearby } from "../nearby.js";
import { fmtDist, fmtDur, fmtTime } from "../units.js";
import { acText, daysText, monthsText, noData } from "../schedule.js";
import { chip, dateText, mount, scheduleGrid, ALLIANCE } from "./common.js";

const FLAGS = [[1, "Seasonal", ""], [2, "Charter", ""], [4, "Seen in tracking only", "warn"], [8, "Not seen recently", "warn"]];

export async function render(el, ctx, v) {
  const { db, globe } = ctx;
  const A = ctx.places(v.a), B = ctx.places(v.b);
  const pairs = [];
  for (const a of A) for (const b of B) {
    const r = a !== b && routeBetween(db, a, b);
    if (r) pairs.push({ a, b, r });
  }
  const scheds = Object.fromEntries(await Promise.all([...new Set(pairs.map((p) => p.a))].map(async (o) => [o, await ctx.sched(o)])));
  if (!ctx.isCurrent()) return;
  const title = html`<span class="code">${v.a.replace("m:", "")}</span> → <span class="code">${v.b.replace("m:", "")}</span>`;
  const header = html`<div class="hero"><h1 style="font-size:30px">${title}</h1></div>
    <p class="sub">${ctx.placeLabel(v.a)} to ${ctx.placeLabel(v.b)} · <a href="#" data-swap>Reverse</a></p>`;

  if (!pairs.length) {
    const alts = alternatives(ctx, A, B);
    globe.showRoutes(A, alts.map((x) => ({ iata: x.b, from: x.a })));
    const node = mount(el, html`${header}<div class="alt">
      <p class="empty">No direct flights between ${ctx.placeLabel(v.a)} and ${ctx.placeLabel(v.b)}.</p>
      ${alts.length ? html`<div class="section"><h2>Direct flights from nearby airports</h2><div class="list">${alts.map((x) => html`
        <button class="row" data-route="${x.a}-${x.b}"><span class="code">${x.a}</span>
          <span class="name">${x.a} → ${x.b}</span>
          <span class="right">${fmtDist(x.r.d, ctx.units.dist)}</span>
          <span class="meta">${x.r.s.map((c) => chip(db, c.al))}<span>${x.offset ? `${fmtDist(x.offset, ctx.units.dist)} from your airports` : ""}</span></span>
        </button>`)}</div></div>` : html`<p class="muted">No nonstop alternatives between nearby airports either.</p>`}
    </div>`.s);
    bind(node, ctx, v);
    return;
  }

  globe.showRoutes(A, pairs.map((p) => ({ iata: p.b, from: p.a })));
  if (pairs.length === 1) globe.highlight(pairs[0].a, pairs[0].b);
  if (ctx.lastFocus !== `${v.a}-${v.b}`) { globe.focus(pairs[0].a, Math.max(...pairs.map((p) => p.r.d))); ctx.lastFocus = `${v.a}-${v.b}`; }
  const node = mount(el, html`${header}${pairs.map((p) => pairCard(ctx, p, scheds[p.a]?.[p.b] || {}))}`.s);
  bind(node, ctx, v);
}

function pairCard(ctx, { a, b, r }, stats) {
  const { db, units } = ctx;
  const t = r.a === a ? r.t[0] : r.t[1];
  const observed = (r.a === a ? r.to[0] : r.to[1]) === 1;
  const shown = r.s.filter((c) => carrierPasses(db, r, c, b, ctx.filters, { [b]: stats }, r.s));
  const hidden = r.s.length - shown.length;
  const all = stats["*"];
  return html`<section class="card">
    <h3><span class="code">${a}</span> → <span class="code">${b}</span>
      <span class="muted" style="font-weight:600">· ${fmtDist(r.d, units.dist)} · ${observed ? "" : "≈ "}${fmtDur(t)}</span></h3>
    ${noData(all) ? html`<p class="muted">No schedule data yet for this route.</p>` : html`
      <dl class="kv"><dt>All airlines</dt><dd>${all.cd ? daysText(all.cd) : "Not flying right now"} · ${monthsText(all.g)}</dd>
      ${all.fw ? html`<dt>Frequency</dt><dd>about ${all.fw} flights a week</dd>` : ""}</dl>`}
    ${shown.map((c) => carrierCard(ctx, c, stats, r.s.length === 1))}
    ${hidden ? html`<p class="note">${hidden} more ${hidden === 1 ? "airline is" : "airlines are"} hidden by your filters.</p>` : ""}
    <div class="links">
      <a href="https://www.google.com/travel/flights?q=${raw(encodeURIComponent(`Flights from ${a} to ${b}`))}" target="_blank" rel="noopener">Google Flights</a>
      <a href="https://www.skyscanner.net/transport/flights/${raw(a.toLowerCase())}/${raw(b.toLowerCase())}/" target="_blank" rel="noopener">Skyscanner</a>
    </div>
  </section>`;
}

function carrierCard(ctx, c, stats, single) {
  const { db, units } = ctx;
  const l = db.airlines.get(c.al) || { n: c.al };
  const s = stats[c.al] ?? (single ? stats["*"] : undefined);
  const badges = FLAGS.filter(([bit]) => c.f & bit).map(([, label, cls]) => html`<span class="badge ${cls}">${label}</span>`);
  const dates = [c.bg && `Starts ${dateText(c.bg)}`, c.rs && `Resumes ${dateText(c.rs)}`, c.en && `Ends ${dateText(c.en)}`].filter(Boolean);
  return html`<div class="carrier card" style="margin:12px 0 0">
    <h3>${chip(db, c.al)} ${l.n}${l.al ? html`<span class="badge">${ALLIANCE[l.al]}</span>` : ""}${badges}</h3>
    ${dates.length ? html`<p class="sub" style="margin:4px 0 0">${dates.join(" · ")}</p>` : ""}
    ${noData(s) ? html`<p class="muted" style="margin:8px 0 0">No schedule data yet.</p>` : html`
      ${scheduleGrid(s)}
      <dl class="kv">
        <dt>Currently</dt><dd>${s.cd ? daysText(s.cd) : "Not flying right now"}</dd>
        <dt>Months</dt><dd>${monthsText(s.g)}</dd>
        ${s.dt?.length ? html`<dt>Departs</dt><dd>${s.dt.map((x) => fmtTime(x, units.h12)).join(", ")} local time</dd>` : ""}
        ${s.ac?.length ? html`<dt>Aircraft</dt><dd>${acText(s.ac)}</dd>` : ""}
        ${s.fw ? html`<dt>Frequency</dt><dd>about ${s.fw} a week</dd>` : ""}
        ${s.bt ? html`<dt>Flight time</dt><dd>${fmtDur(s.bt)}</dd>` : ""}
        ${s.ls ? html`<dt>Last seen</dt><dd>${dateText(s.ls)}</dd>` : ""}
      </dl>`}
    ${safeUrl(l.web) ? html`<div class="links"><a href="${safeUrl(l.web)}" target="_blank" rel="noopener">${l.n} website</a></div>` : ""}
  </div>`;
}

function alternatives(ctx, A, B) {
  const { db } = ctx;
  const near = (codes) => {
    const m = new Map(codes.map((c) => [c, 0]));
    for (const c of codes) for (const x of nearby(db, c, 150)) if (!m.has(x.iata)) m.set(x.iata, x.km);
    return m;
  };
  const NA = near(A), NB = near(B), out = [];
  for (const [a, da] of NA) for (const [b, dbk] of NB) {
    const r = a !== b && routeBetween(db, a, b);
    if (r) out.push({ a, b, r, offset: da + dbk });
  }
  return out.sort((x, y) => x.offset - y.offset || x.r.d - y.r.d).slice(0, 8);
}

function bind(node, ctx, v) {
  on(node, "click", "[data-swap]", (e) => { e.preventDefault(); ctx.go({ view: "route", a: v.b, b: v.a }); });
  on(node, "click", "[data-route]", (e, b) => { const [a, d] = b.dataset.route.split("-"); ctx.go({ view: "route", a, b: d }); });
}
