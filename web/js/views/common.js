// Small rendering helpers shared by the views.
import { html, raw } from "../ui.js";
import { DAYS, MONTHS } from "../schedule.js";

const SAFE_COLOR = /^#[0-9a-f]{6}$/i;
export const color = (c) => (SAFE_COLOR.test(c || "") ? c : "#888888");
export const airlineCode = (l) => l?.iata || l?.icao || (l?.id || "").replace(/^~/, "").slice(0, 3);

export function chip(db, id) {
  const l = db.airlines.get(id);
  return html`<span class="al" title="${l?.n || id}"><i class="dot" style="background:${raw(color(l?.col))}"></i>${airlineCode(l) || id}</span>`;
}

export function dayStrip(mask) {
  return html`<span class="days" aria-label="Days flown">${DAYS.map((d, i) =>
    html`<i class="${(mask || 0) & (1 << i) ? "on" : ""}" title="${d}">${d[0]}</i>`)}</span>`;
}

export function scheduleGrid(stats) {
  const head = DAYS.map((d) => html`<span class="h">${d.slice(0, 2)}</span>`);
  const rows = MONTHS.map((m, i) => html`<span class="m">${m}</span>${DAYS.map((d, j) =>
    html`<span class="c ${(stats?.g?.[i] || 0) & (1 << j) ? "on" : ""}" title="${m} · ${d}"></span>`)}`);
  return html`<div class="grid" role="img" aria-label="Months and weekdays this route was flown"><span></span>${head}${rows}</div>`;
}

export function dateText(iso) {
  if (!iso) return "";
  const [y, m, d] = iso.split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}

export function localTime(tz, h12) {
  try {
    return new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "numeric", minute: "2-digit", hour12: h12, weekday: "short" }).format(new Date());
  } catch {
    return "";
  }
}

export const ALLIANCE = { star: "Star Alliance", oneworld: "oneworld", skyteam: "SkyTeam" };
export const CONTINENT = { AF: "Africa", AN: "Antarctica", AS: "Asia", EU: "Europe", NA: "North America", OC: "Oceania", SA: "South America" };

// Replace the view's content with a fresh node (so listeners from earlier renders go away with it).
export function mount(el, markup) {
  const node = document.createElement("div");
  node.innerHTML = markup;
  el.replaceChildren(node);
  el.scrollTop = 0;
  return node;
}

export const plural = (n, word, many = `${word}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? word : many}`;
