#!/usr/bin/env bash
# Serve the app locally: http://localhost:8000
cd "$(dirname "$0")/../web" && exec python3 -m http.server "${1:-8000}"
