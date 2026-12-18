// Where every piece of data comes from, and how accurate it is.
import { html, safeUrl } from "../ui.js";
import { dateText, mount } from "./common.js";

const NOTES = {
  OurAirports: "Airport names, codes and locations.",
  Wikipedia: "Which airlines fly where, seasonal and charter notes, start and end dates (“Airlines and destinations” tables).",
  Wikidata: "Airport and airline codes and airline websites.",
  "adsb.lol": "Weekdays, months, departure times, aircraft and flight times, worked out from real flights in a global aircraft-tracking archive.",
  "NASA POWER": "Monthly climate averages (2001–2025).",
  "Natural Earth": "Country shapes.",
};

export function render(el, ctx) {
  ctx.globe.clear();
  const src = ctx.db.meta.sources || {};
  mount(el, html`
    <div class="hero"><h1 style="font-size:28px">Sources and credits</h1></div>
    <p class="sub">RouteAtlas is a personal, non-commercial tool built only from open data.</p>
    <div class="list">${Object.entries(src).map(([name, s]) => html`<div class="card">
      <h3>${name}</h3><p class="sub" style="margin:2px 0 6px">${NOTES[name] || ""}</p>
      <dl class="kv"><dt>Licence</dt><dd>${s.license}</dd><dt>As of</dt><dd>${/^\d{4}-\d\d-\d\d$/.test(s.date || "") ? dateText(s.date) : s.date || "—"}</dd>
      <dt>Link</dt><dd>${safeUrl(s.url) ? html`<a href="${safeUrl(s.url)}" target="_blank" rel="noopener">${s.url}</a>` : "—"}</dd></dl></div>`)}</div>
    <div class="section"><h2>How accurate is it?</h2>
      <p class="note">Route lists are only as current as the Wikipedia articles they come from; each airport shows when its article was last edited.
        Weekdays and months come from flights actually observed in sample weeks, so rare or new flights can be missing,
        and regions with little tracking coverage may show “No schedule data yet”. Flight times marked ≈ are estimates.</p></div>
    <div class="section"><h2>Software and fonts</h2>
      <p class="note">MapLibre GL JS (BSD-3-Clause), topojson-client (ISC), Manrope and Space Grotesk (SIL OFL), Noto Sans map labels (SIL OFL).
        Route data derived from Wikipedia is shared under CC BY-SA 4.0; schedule data derived from adsb.lol under ODbL 1.0.</p></div>`.s);
}
