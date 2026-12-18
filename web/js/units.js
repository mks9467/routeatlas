// Unit preferences and formatting.
const KM_PER_MI = 1.609344;

export function defaultUnits(lang) {
  const us = /^en-(US|LR|MM)$/i.test(lang || "");
  return { dist: us ? "mi" : "km", temp: us ? "F" : "C", h12: us };
}

const num = (n) => Math.round(n).toLocaleString("en-US");

export function fmtDist(km, unit) {
  return unit === "mi" ? `${num(km / KM_PER_MI)} mi` : `${num(km)} km`;
}

export function fmtDur(min) {
  const h = Math.floor(min / 60), m = Math.round(min % 60);
  return h ? `${h}h ${String(m).padStart(2, "0")}m` : `${m}m`;
}

export function fmtTemp(c, unit) {
  return `${Math.round(unit === "F" ? c * 9 / 5 + 32 : c)}°`;
}

export function fmtTime(hhmm, h12) {
  if (!h12) return hhmm;
  const [h, m] = hhmm.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`;
}
