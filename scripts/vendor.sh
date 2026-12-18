#!/usr/bin/env bash
# Fetch the app's third-party files into web/vendor and web/data (run once; results are committed).
set -euo pipefail
cd "$(dirname "$0")/.."
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
npm_file() {  # package version path-in-package destination
  local pkg=$1 ver=$2 path=$3 dest=$4 base
  base=$(basename "$pkg")
  if [ ! -f "$TMP/$base-$ver/package.json" ]; then
    mkdir -p "$TMP/$base-$ver"
    curl -sSL "https://registry.npmjs.org/$pkg/-/$base-$ver.tgz" | tar xz -C "$TMP/$base-$ver" --strip-components=1
  fi
  mkdir -p "$(dirname "$dest")"
  cp "$TMP/$base-$ver/$path" "$dest"
}
npm_file maplibre-gl 5.24.1 dist/maplibre-gl.js web/vendor/maplibre-gl.js
npm_file maplibre-gl 5.24.1 dist/maplibre-gl.css web/vendor/maplibre-gl.css
npm_file maplibre-gl 5.24.1 LICENSE.txt web/vendor/LICENSE-maplibre.txt
npm_file topojson-client 3.1.0 dist/topojson-client.min.js web/vendor/topojson-client.min.js
npm_file topojson-client 3.1.0 LICENSE web/vendor/LICENSE-topojson.txt
npm_file world-atlas 2.0.2 countries-50m.json web/data/countries-50m.json
for w in 400 600 800; do
  npm_file @fontsource/manrope 5.3.2 files/manrope-latin-$w-normal.woff2 web/vendor/fonts/manrope-$w.woff2
done
npm_file @fontsource/space-grotesk 5.3.1 files/space-grotesk-latin-600-normal.woff2 web/vendor/fonts/space-grotesk-600.woff2
npm_file @fontsource/manrope 5.3.2 LICENSE web/vendor/fonts/LICENSE-OFL.txt
for r in 0-255 256-511; do
  mkdir -p "web/vendor/glyphs/Noto Sans Medium"
  curl -sSL "https://raw.githubusercontent.com/protomaps/basemaps-assets/main/fonts/Noto%20Sans%20Medium/$r.pbf" \
    -o "web/vendor/glyphs/Noto Sans Medium/$r.pbf"
done
echo "vendored:"; find web/vendor web/data/countries-50m.json -type f | sort
