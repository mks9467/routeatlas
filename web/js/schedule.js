// Turning schedule stats into words: weekdays, months, aircraft.
export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function runs(on, labels, wrap) {
  const n = on.length;
  if (on.every(Boolean)) return null;
  let start = 0;
  if (wrap) { while (on[start]) start++; }                 // begin just after a gap so wrapped runs stay whole
  const parts = [];
  let i = 0;
  while (i < n) {
    const k = (start + i) % n;
    if (!on[k]) { i++; continue; }
    let j = i;
    while (j + 1 < n && on[(start + j + 1) % n]) j++;
    const len = j - i + 1, a = labels[k], b = labels[(start + j) % n];
    if (len >= 3) parts.push(`${a}–${b}`);
    else for (let x = i; x <= j; x++) parts.push(labels[(start + x) % n]);
    i = j + 1;
  }
  return parts.join(", ") || "—";
}

export function daysText(mask) {
  if (mask === 127) return "Daily";
  return runs(DAYS.map((_, i) => Boolean(mask & (1 << i))), DAYS, false) || "Daily";
}

export function monthsText(grid) {
  const on = MONTHS.map((_, i) => Boolean(grid?.[i]));
  if (on.every(Boolean)) return "Year-round";
  return runs(on, MONTHS, true);
}

export const noData = (stats) => !stats || !Array.isArray(stats.g) || stats.g.every((x) => !x);

export function operates(stats, weekday, month) {
  if (noData(stats)) return false;
  if (month != null) {
    const m = stats.g[month - 1] || 0;
    return weekday == null ? m !== 0 : Boolean(m & (1 << weekday));
  }
  if (weekday != null) return Boolean((stats.cd || 0) & (1 << weekday));
  return true;
}

export function gridCells(stats) {
  const cells = [];
  for (let m = 1; m <= 12; m++) {
    for (let d = 0; d < 7; d++) cells.push({ month: m, day: d, on: Boolean((stats?.g?.[m - 1] || 0) & (1 << d)) });
  }
  return cells;
}

const FAMILIES = [
  [/^A38/, "Airbus A380"], [/^A35/, "Airbus A350"], [/^A33|^A34/, "Airbus A330/A340"], [/^A3[12]|^A19|^A2[01]N/, "Airbus A320 family"],
  [/^BCS/, "Airbus A220"], [/^B74/, "Boeing 747"], [/^B77/, "Boeing 777"], [/^B78/, "Boeing 787"], [/^B76/, "Boeing 767"],
  [/^B75/, "Boeing 757"], [/^B73|^B3[789]M/, "Boeing 737"], [/^E1[79]|^E2[9]|^E75|^E190|^E195/, "Embraer E-Jet"],
  [/^E13|^E14|^E145/, "Embraer ERJ"], [/^CRJ/, "Bombardier CRJ"], [/^AT[4-7]/, "ATR"], [/^DH8/, "Dash 8"],
  [/^SU95/, "Superjet 100"], [/^C919/, "COMAC C919"], [/^ARJ/, "COMAC ARJ21"],
];

export function aircraftFamily(type) {
  for (const [re, name] of FAMILIES) if (re.test(type)) return name;
  return type;
}

export const acText = (ac) => (ac || []).map(([t, s]) => `${aircraftFamily(t)} ${Math.round(s * 100)}%`).join(", ");
