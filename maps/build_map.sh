#!/usr/bin/env bash
# Воспроизводимая сборка maps/regions.topo.json (CONTRACTS §14.2, задача 1e).
# Нужны: bash, curl, sha256sum, python3 (stdlib), node + npx (mapshaper скачивается с закреплённой версией).
# Запуск: bash maps/build_map.sh   (из любого каталога; результат — maps/regions.topo.json)
set -euo pipefail

SRC_REPO="timurkanaz/Russia_geojson_OSM"
SRC_COMMIT="5af46d6dab9a502713611846892e4185f157dab7"          # закреплённый коммит исходника
SRC_PATH="GeoJson%27s/Countries/Russia_regions.geojson"         # GeoJson's/Countries/Russia_regions.geojson
SRC_SHA256="ea2591538e5f2191ddb7ca1e5f02e02761fc73e94b73363070c3cdcc54115bd1"
MAPSHAPER_VERSION="0.8.23"
SIMPLIFY="1.5%"                                                  # доля сохраняемых вершин (Visvalingam)
QUANTIZATION="100000"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="${MAP_WORKDIR:-${TMPDIR:-/tmp}/taxi-map-build}"
mkdir -p "$WORK"

SRC_FILE="$WORK/Russia_regions.geojson"
if [ ! -f "$SRC_FILE" ] || [ "$(sha256sum "$SRC_FILE" | cut -d' ' -f1)" != "$SRC_SHA256" ]; then
  curl -fsSL -o "$SRC_FILE" \
    "https://raw.githubusercontent.com/$SRC_REPO/$SRC_COMMIT/$SRC_PATH"
fi
echo "$SRC_SHA256  $SRC_FILE" | sha256sum -c -

# 1. названия -> geo_code (§4.1), сдвиг западных долгот +360 (антимеридиан)
python3 -I "$HERE/prepare_geo.py" "$SRC_FILE" "$WORK/regions.json"

# 2. слияние частей одного субъекта, упрощение, TopoJSON (имя входного файла = имя объекта «regions»)
npx --yes "mapshaper@$MAPSHAPER_VERSION" "$WORK/regions.json" \
  -dissolve geo_code \
  -simplify "$SIMPLIFY" keep-shapes \
  -filter-fields geo_code \
  -o "$HERE/regions.topo.json" format=topojson quantization="$QUANTIZATION"

ls -l "$HERE/regions.topo.json"
