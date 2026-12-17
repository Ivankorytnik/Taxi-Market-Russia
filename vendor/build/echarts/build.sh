#!/usr/bin/env bash
# Воспроизводимая сборка vendor/: ECharts 6.1.0 (выборочная), Tabulator 6.7.1, topojson-client 3.1.0.
# Нужны node и npm. Версии закреплены в package.json и package-lock.json.
# После запуска обновите vendor/manifest.json:  python3 vendor/build/manifest.py
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
vendor="$(cd "$here/../.." && pwd)"
cd "$here"
npm ci --no-audit --no-fund
mkdir -p "$vendor/echarts" "$vendor/tabulator" "$vendor/topojson-client"

# ECharts: IIFE с глобальной переменной echarts
npx esbuild entry.js --bundle --minify --format=iife --global-name=echarts \
  --legal-comments=none --target=es2019 --outfile="$vendor/echarts/echarts.custom.min.js"
cp node_modules/echarts/LICENSE "$vendor/echarts/LICENSE"
cp node_modules/echarts/NOTICE "$vendor/echarts/NOTICE"

# Tabulator: готовые dist-файлы
cp node_modules/tabulator-tables/dist/js/tabulator.min.js "$vendor/tabulator/tabulator.min.js"
cp node_modules/tabulator-tables/dist/css/tabulator.min.css "$vendor/tabulator/tabulator.min.css"
cp node_modules/tabulator-tables/LICENSE "$vendor/tabulator/LICENSE"

# topojson-client
cp node_modules/topojson-client/dist/topojson-client.min.js "$vendor/topojson-client/topojson-client.min.js"
cp node_modules/topojson-client/LICENSE "$vendor/topojson-client/LICENSE"
echo "готово"
