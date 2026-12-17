# maps/ — границы субъектов для карты атласа

| Файл | Назначение |
|---|---|
| `regions.topo.json` | TopoJSON, объект `regions`, 85 субъектов, свойство `geo_code` (CONTRACTS §4.1) |
| `build_map.sh` | воспроизводимая сборка (`bash maps/build_map.sh`; нужны curl, python3, node/npx) |
| `prepare_geo.py` | шаг сборки: названия → `geo_code`, сдвиг антимеридиана |
| `preview.png` | предпросмотр (matplotlib по `regions.topo.json`) |

## Источник и лицензия
- Исходник: [timurkanaz/Russia_geojson_OSM](https://github.com/timurkanaz/Russia_geojson_OSM), коммит `5af46d6dab9a502713611846892e4185f157dab7`, файл `GeoJson's/Countries/Russia_regions.geojson` (sha256 `ea25915…15bd1`). Границы получены автором из OpenStreetMap через Nominatim. У репозитория исходника нет файла лицензии; данные происходят из OSM, поэтому действует **ODbL 1.0**.
- Производная база (упрощённая геометрия) распространяется на условиях ODbL. Обязательная атрибуция в атласе и в любых копиях: **© участники OpenStreetMap, ODbL** (https://www.openstreetmap.org/copyright).
- Реестр: `sources/registry/map.csv`.

## Что делает сборка
1. Скачивает исходник по закреплённому коммиту, проверяет sha256.
2. `prepare_geo.py`: сопоставляет 85 названий с кодами (ISO 3166-2:RU; `RU-CR`, `RU-SEV` — коды проекта), прибавляет 360° к западным долготам, края разреза по 180° смыкает (179.99…180.01 → 180).
3. mapshaper 0.8.23 (`npx`, версия закреплена): `-dissolve geo_code` (склеивает части, разрезанные по 180°, — Чукотка и остров Врангеля цельные), `-simplify 1.5% keep-shapes`, TopoJSON с квантованием 100000.

Долготы в файле 19,7…190,3 (> 180 для Чукотки). Для проекции ECharts нужен соответствующий центр/`boundingCoords`.

## Чего нет на карте
В исходнике нет 4 субъектов: `RU-DON`, `RU-LUG`, `RU-ZAP`, `RU-KHE`. Собственная геометрия не строится (ARCHITECTURE §10.1); в атласе — подпись «нет на карте, данные — в таблицах».

## Проверка
`python3 tests/checks/map.py` (G5): размер ≤ 400 КБ, 85 объектов, `geo_code` у каждого, долготы в [19, 191], коды = `on_map=1` в `regions.csv` (если файл уже есть).
