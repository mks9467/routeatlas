// Climate normals per airport: lookup, range matching and colour scales.
export function monthOf(clim, iata, month) {
  const v = clim?.[iata];
  if (!v) return null;
  const i = (month - 1) * 4;
  return { hi: v[i], lo: v[i + 1], pr: v[i + 2], cl: v[i + 3] };
}

export function matches(rec, ranges) {
  if (!rec) return false;
  for (const [k, r] of Object.entries(ranges || {})) {
    if (!r) continue;
    if (rec[k] < r[0] || rec[k] > r[1]) return false;
  }
  return true;
}

const clamp = (x, a, b) => Math.max(a, Math.min(b, x));

export function color(metric, v) {
  if (metric === "pr") return `hsl(205 ${Math.round(40 + clamp(v / 300, 0, 1) * 45)}% ${Math.round(78 - clamp(v / 300, 0, 1) * 45)}%)`;
  if (metric === "cl") return `hsl(${Math.round(48 - clamp(v / 100, 0, 1) * 48 + clamp(v / 100, 0, 1) * 200)} ${Math.round(80 - clamp(v / 100, 0, 1) * 70)}% 55%)`;
  const f = clamp((v + 10) / 50, 0, 1);
  return `hsl(${Math.round(250 * (1 - f))} 75% 52%)`;
}

export const hueOf = (hsl) => Number(/hsl\((\d+)/.exec(hsl)[1]);
