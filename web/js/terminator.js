// Sun position and night/twilight polygons for the day-night shading.
const rad = (d) => (d * Math.PI) / 180;
const deg = (r) => (r * 180) / Math.PI;
const wrap = (lon) => ((((lon + 180) % 360) + 360) % 360) - 180;

export function subsolar(date) {
  const n = date.getTime() / 86400000 + 2440587.5 - 2451545.0;
  const L = 280.46 + 0.9856474 * n;
  const g = rad(357.528 + 0.9856003 * n);
  const lambda = rad(L + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g));
  const eps = rad(23.439 - 0.0000004 * n);
  const decl = Math.asin(Math.sin(eps) * Math.sin(lambda));
  const ra = Math.atan2(Math.cos(eps) * Math.sin(lambda), Math.cos(lambda));
  const gmst = 280.46061837 + 360.98564736629 * n;
  return { lat: deg(decl), lon: wrap(deg(ra) - gmst) };
}

export function sunAltitude(date, lat, lon) {
  const s = subsolar(date);
  const c = Math.sin(rad(lat)) * Math.sin(rad(s.lat)) + Math.cos(rad(lat)) * Math.cos(rad(s.lat)) * Math.cos(rad(lon - s.lon));
  return 90 - deg(Math.acos(Math.max(-1, Math.min(1, c))));
}

function destination(lat, lon, bearing, dist) {
  const p1 = rad(lat), d = rad(dist), b = rad(bearing);
  const p2 = Math.asin(Math.sin(p1) * Math.cos(d) + Math.cos(p1) * Math.sin(d) * Math.cos(b));
  const l2 = rad(lon) + Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(p1), Math.cos(d) - Math.sin(p1) * Math.sin(p2));
  return [deg(l2), deg(p2)];
}

// Ring of points `radius` degrees from the center; closes over a pole when the cap contains one.
function capRing(lat, lon, radius, steps) {
  const pts = [];
  for (let i = 0; i < steps; i++) pts.push(destination(lat, lon, (360 * i) / steps, radius));
  const north = lat + radius >= 90 - 1e-9 && lat >= 0;
  const south = lat - radius <= -90 + 1e-9 && lat < 0;
  if (!north && !south) {
    const ring = [pts[0]];
    for (const p of pts.slice(1)) {
      let x = p[0];
      const prev = ring[ring.length - 1][0];
      while (x - prev > 180) x -= 360;
      while (x - prev < -180) x += 360;
      ring.push([x, p[1]]);
    }
    ring.push(ring[0]);
    return ring;
  }
  const sorted = pts.map(([x, y]) => [wrap(x), y]).sort((a, b) => a[0] - b[0]);
  const first = sorted[0], last = sorted[sorted.length - 1];
  const span = first[0] + 360 - last[0];
  const edgeLat = span > 0 ? last[1] + ((180 - last[0]) / span) * (first[1] - last[1]) : first[1];
  const pole = north ? 90 : -90;
  return [[-180, edgeLat], ...sorted, [180, edgeLat], [180, pole], [-180, pole], [-180, edgeLat]];
}

export function nightCaps(date, steps = 180) {
  const s = subsolar(date);
  const lat = -s.lat, lon = wrap(s.lon + 180);
  return {
    type: "FeatureCollection",
    features: [0, -6, -12, -18].map((h, band) => ({
      type: "Feature",
      properties: { band },
      geometry: { type: "Polygon", coordinates: [capRing(lat, lon, 90 + h, steps)] },
    })),
  };
}
