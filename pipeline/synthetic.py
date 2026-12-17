"""Синтетические данные для atlas-preview (Ф4, CONTRACTS.md §10.2, §14.2).

Всё здесь выдумано генератором и годится ТОЛЬКО для проверки интерфейса: числа не имеют отношения к рынку.
Набор строк строится по каталогу data/indicators.yml, кодам §4.1 (89 субъектов, 65 городов из cities_300k_R0.csv),
периодам 2025, 2025Q1–2026Q3, с пропусками, явными строками «нет данных:» и оценками с диапазонами.

Карта: пока нет maps/regions.topo.json (задача 1e), строится плиточная заглушка (прямоугольники по федеральным
округам). Если файл есть, build.py берёт его.

TODO(Ф0): константы схемы (столбцы CSV, enum'ы) заменить импортом из pipeline.schema, когда файл появится.
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
from pathlib import Path

# --- TODO(Ф0): заменить на pipeline.schema --------------------------------------------------------------------
INDICATOR_COLUMNS = ["indicator_id", "period", "geo_code", "dims", "value", "value_min", "value_max", "unit", "kind",
                     "confidence", "method_id", "source_id", "source_page", "as_of", "notes"]
SOURCE_COLUMNS = ["source_id", "url", "org", "title", "doc_type", "published", "checked", "access", "primary",
                  "license", "archive_url", "raw_path", "sha256", "notes"]
REGION_COLUMNS = ["geo_code", "iso_official", "name_ru", "name_short", "subject_type", "fd_code", "oktmo", "okato",
                  "population_2025", "population_2026", "population_source_id", "on_map", "capital_geo_code", "notes"]
CITY_COLUMNS = ["geo_code", "name_ru", "region_code", "is_federal_city", "oktmo", "lat", "lon", "population_2025",
                "population_2026", "pop_group", "population_source_id", "notes"]
FD_COLUMNS = ["geo_code", "name_ru", "source_id", "notes"]
VEHICLE_COLUMNS = ["model_id", "make_id", "make_name", "model_name", "aliases", "vehicle_class", "powertrain",
                   "brand_country", "assembly_in_ru", "localization_status", "localization_listed_from",
                   "localization_source_id", "notes"]
AGGREGATOR_COLUMNS = ["aggregator_id", "name_ru", "brand", "entity_type", "legal_name", "inn", "ogrn", "parent_group",
                      "website", "source_id", "notes"]
REGULATION_COLUMNS = ["norm_id", "level", "geo_code", "topic", "doc_type", "doc_number", "title", "adopted",
                      "effective_from", "effective_to", "status", "summary", "source_id", "as_of", "notes"]
# ------------------------------------------------------------------------------------------------------------------

FDS = [("FD-CEN", "Центральный федеральный округ"), ("FD-NWE", "Северо-Западный федеральный округ"),
       ("FD-SOU", "Южный федеральный округ"), ("FD-NCA", "Северо-Кавказский федеральный округ"),
       ("FD-VOL", "Приволжский федеральный округ"), ("FD-URA", "Уральский федеральный округ"),
       ("FD-SIB", "Сибирский федеральный округ"), ("FD-FEA", "Дальневосточный федеральный округ")]

# (код, название, ФО, население тыс. — округлённо, для весов синтетики)
_R = [
    ("RU-BEL", "Белгородская область", "CEN", 1550), ("RU-BRY", "Брянская область", "CEN", 1210),
    ("RU-VLA", "Владимирская область", "CEN", 1340), ("RU-VOR", "Воронежская область", "CEN", 2320),
    ("RU-IVA", "Ивановская область", "CEN", 960), ("RU-KLU", "Калужская область", "CEN", 1000),
    ("RU-KOS", "Костромская область", "CEN", 600), ("RU-KRS", "Курская область", "CEN", 1090),
    ("RU-LIP", "Липецкая область", "CEN", 1130), ("RU-MOS", "Московская область", "CEN", 8800),
    ("RU-ORL", "Орловская область", "CEN", 710), ("RU-RYA", "Рязанская область", "CEN", 1090),
    ("RU-SMO", "Смоленская область", "CEN", 900), ("RU-TAM", "Тамбовская область", "CEN", 1000),
    ("RU-TVE", "Тверская область", "CEN", 1230), ("RU-TUL", "Тульская область", "CEN", 1480),
    ("RU-YAR", "Ярославская область", "CEN", 1230), ("RU-MOW", "г. Москва", "CEN", 13300),
    ("RU-KR", "Республика Карелия", "NWE", 520), ("RU-KO", "Республика Коми", "NWE", 710),
    ("RU-ARK", "Архангельская область", "NWE", 1000), ("RU-NEN", "Ненецкий автономный округ", "NWE", 44),
    ("RU-VLG", "Вологодская область", "NWE", 1100), ("RU-KGD", "Калининградская область", "NWE", 1050),
    ("RU-LEN", "Ленинградская область", "NWE", 2100), ("RU-MUR", "Мурманская область", "NWE", 640),
    ("RU-NGR", "Новгородская область", "NWE", 580), ("RU-PSK", "Псковская область", "NWE", 600),
    ("RU-SPE", "г. Санкт-Петербург", "NWE", 5650),
    ("RU-AD", "Республика Адыгея", "SOU", 500), ("RU-KL", "Республика Калмыкия", "SOU", 270),
    ("RU-KDA", "Краснодарский край", "SOU", 5800), ("RU-AST", "Астраханская область", "SOU", 1000),
    ("RU-VGG", "Волгоградская область", "SOU", 2480), ("RU-ROS", "Ростовская область", "SOU", 4150),
    ("RU-CR", "Республика Крым", "SOU", 1900), ("RU-SEV", "г. Севастополь", "SOU", 560),
    ("RU-DON", "Донецкая Народная Республика", "SOU", 4100), ("RU-LUG", "Луганская Народная Республика", "SOU", 2100),
    ("RU-ZAP", "Запорожская область", "SOU", 1100), ("RU-KHE", "Херсонская область", "SOU", 450),
    ("RU-DA", "Республика Дагестан", "NCA", 3200), ("RU-IN", "Республика Ингушетия", "NCA", 520),
    ("RU-KB", "Кабардино-Балкарская Республика", "NCA", 900), ("RU-KC", "Карачаево-Черкесская Республика", "NCA", 470),
    ("RU-SE", "Республика Северная Осетия — Алания", "NCA", 690), ("RU-CE", "Чеченская Республика", "NCA", 1550),
    ("RU-STA", "Ставропольский край", "NCA", 2900),
    ("RU-BA", "Республика Башкортостан", "VOL", 4000), ("RU-ME", "Республика Марий Эл", "VOL", 670),
    ("RU-MO", "Республика Мордовия", "VOL", 780), ("RU-TA", "Республика Татарстан", "VOL", 4050),
    ("RU-UD", "Удмуртская Республика", "VOL", 1440), ("RU-CU", "Чувашская Республика", "VOL", 1200),
    ("RU-PER", "Пермский край", "VOL", 2560), ("RU-KIR", "Кировская область", "VOL", 1130),
    ("RU-NIZ", "Нижегородская область", "VOL", 3100), ("RU-ORE", "Оренбургская область", "VOL", 1830),
    ("RU-PNZ", "Пензенская область", "VOL", 1260), ("RU-SAM", "Самарская область", "VOL", 3150),
    ("RU-SAR", "Саратовская область", "VOL", 2400), ("RU-ULY", "Ульяновская область", "VOL", 1190),
    ("RU-KGN", "Курганская область", "URA", 800), ("RU-SVE", "Свердловская область", "URA", 4200),
    ("RU-TYU", "Тюменская область", "URA", 1600), ("RU-KHM", "Ханты-Мансийский АО — Югра", "URA", 1700),
    ("RU-YAN", "Ямало-Ненецкий автономный округ", "URA", 540), ("RU-CHE", "Челябинская область", "URA", 3400),
    ("RU-ALT", "Алтайский край", "SIB", 2150), ("RU-AL", "Республика Алтай", "SIB", 220),
    ("RU-TY", "Республика Тыва", "SIB", 340), ("RU-KK", "Республика Хакасия", "SIB", 530),
    ("RU-IRK", "Иркутская область", "SIB", 2350), ("RU-KEM", "Кемеровская область — Кузбасс", "SIB", 2600),
    ("RU-KYA", "Красноярский край", "SIB", 2850), ("RU-NVS", "Новосибирская область", "SIB", 2800),
    ("RU-OMS", "Омская область", "SIB", 1800), ("RU-TOM", "Томская область", "SIB", 1070),
    ("RU-BU", "Республика Бурятия", "FEA", 970), ("RU-ZAB", "Забайкальский край", "FEA", 1000),
    ("RU-SA", "Республика Саха (Якутия)", "FEA", 990), ("RU-KAM", "Камчатский край", "FEA", 310),
    ("RU-PRI", "Приморский край", "FEA", 1800), ("RU-KHA", "Хабаровский край", "FEA", 1290),
    ("RU-AMU", "Амурская область", "FEA", 760), ("RU-MAG", "Магаданская область", "FEA", 130),
    ("RU-SAK", "Сахалинская область", "FEA", 590), ("RU-YEV", "Еврейская автономная область", "FEA", 150),
    ("RU-CHU", "Чукотский автономный округ", "FEA", 48),
]
NOT_ISO = {"RU-CR", "RU-SEV", "RU-DON", "RU-LUG", "RU-ZAP", "RU-KHE"}
NOT_ON_MAP = {"RU-DON", "RU-LUG", "RU-ZAP", "RU-KHE"}
FEDERAL_CITIES = {"RU-MOW", "RU-SPE", "RU-SEV"}
assert len(_R) == 89

REGIONS = [{"geo_code": c, "iso_official": 0 if c in NOT_ISO else 1, "name_ru": n, "name_short": n,
            "fd_code": "FD-" + fd, "population_2025": p * 1000, "population_2026": p * 1000,
            "on_map": 0 if c in NOT_ON_MAP else 1} for c, n, fd, p in _R]

_ICAO = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z", "и": "i",
         "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
         "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "ie", "ы": "y",
         "ь": "", "э": "e", "ю": "iu", "я": "ia"}


def translit(name: str) -> str:
    """Транслитерация по таблице ICAO Doc 9303 (CONTRACTS.md §4.1); пробел и дефис -> «-»."""
    out = []
    for ch in name.lower():
        if ch in (" ", "-"):
            out.append("-")
        else:
            out.append(_ICAO.get(ch, ch))
    return "".join(out)


def city_code(region_code: str, name: str) -> str:
    return f"{region_code}.{translit(name)}"


def load_cities_r0(root: Path) -> list[dict]:
    """65 городов 300k+ из data/reference/cities_300k_R0.csv с кодами по §4.1."""
    by_name = {r["name_ru"]: r["geo_code"] for r in REGIONS}
    out = []
    with (root / "data" / "reference" / "cities_300k_R0.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            rc = by_name[r["region"]]
            out.append({"geo_code": city_code(rc, r["city"]), "name_ru": r["city"], "region_code": rc,
                        "is_federal_city": 1 if rc in FEDERAL_CITIES else 0,
                        "population_2025": int(r["pop_2025_thousand"]) * 1000,
                        "population_2026": int(r["pop_2025_thousand"]) * 1000,
                        "pop_group": r["group"]})
    return out


# --------------------------------------------------------------------------------------------------------------
# Карта-заглушка: плитки по федеральным округам в «псевдокоординатах» 19…191 по долготе
# --------------------------------------------------------------------------------------------------------------
def stub_topology() -> dict:
    rows_per_col = 6
    tile_w, tile_h, pad = 8.2, 5.5, 0.3
    lon0, lat_top, gap = 21.0, 80.0, 0.5
    arcs, geoms = [], []
    col = 0.0
    for fd_code, _ in FDS:
        members = [r for r in REGIONS if r["fd_code"] == fd_code and r["on_map"]]
        ncols = -(-len(members) // rows_per_col)
        for k, r in enumerate(members):
            cx, cy = divmod(k, rows_per_col)
            x0 = lon0 + (col + cx) * tile_w + pad
            x1 = lon0 + (col + cx + 1) * tile_w - pad
            y1 = lat_top - cy * tile_h - pad
            y0 = lat_top - (cy + 1) * tile_h + pad
            ring = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
            arcs.append(ring)
            geoms.append({"type": "Polygon", "arcs": [[len(arcs) - 1]],
                          "properties": {"geo_code": r["geo_code"], "name": r["geo_code"]}})
        col += ncols + gap
    return {"type": "Topology", "objects": {"regions": {"type": "GeometryCollection", "geometries": geoms}},
            "arcs": arcs}


def topo_centroids(topo: dict) -> dict[str, tuple[float, float]]:
    """Центроиды (lon, lat) самого большого кольца каждого объекта TopoJSON; geo_code из properties."""
    tr = topo.get("transform")
    decoded = []
    for arc in topo["arcs"]:
        pts, x, y = [], 0, 0
        for p in arc:
            if tr:
                x += p[0]
                y += p[1]
                pts.append((x * tr["scale"][0] + tr["translate"][0], y * tr["scale"][1] + tr["translate"][1]))
            else:
                pts.append((p[0], p[1]))
        decoded.append(pts)

    def ring_points(idx_list):
        pts = []
        for i in idx_list:
            a = decoded[i] if i >= 0 else decoded[~i][::-1]
            pts.extend(a if not pts else a[1:])
        return pts

    def area_centroid(pts):
        a = cx = cy = 0.0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            w = x0 * y1 - x1 * y0
            a += w
            cx += (x0 + x1) * w
            cy += (y0 + y1) * w
        if abs(a) < 1e-12:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            return 0.0, (sum(xs) / len(xs), sum(ys) / len(ys))
        return abs(a) / 2, (cx / (3 * a), cy / (3 * a))

    out = {}
    for obj in topo["objects"].values():
        for g in obj.get("geometries", []):
            code = (g.get("properties") or {}).get("geo_code")
            if not code:
                continue
            polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
            best = None
            for poly in polys:
                area, c = area_centroid(ring_points(poly[0]))
                if best is None or area > best[0]:
                    best = (area, c)
            if best:
                out[code] = best[1]
    return out


# --------------------------------------------------------------------------------------------------------------
# Справочные наборы
# --------------------------------------------------------------------------------------------------------------
MODELS = [  # model_id, марка, модель, класс, привод, статус локализации
    ("lada.vesta", "Lada", "Vesta", "C", "ice", "listed"), ("lada.largus", "Lada", "Largus", "M", "ice", "listed"),
    ("hyundai.solaris", "Hyundai", "Solaris", "B", "ice", "not_listed"), ("kia.rio", "Kia", "Rio", "B", "ice", "not_listed"),
    ("skoda.rapid", "Skoda", "Rapid", "C", "ice", "not_listed"), ("volkswagen.polo", "Volkswagen", "Polo", "B", "ice", "not_listed"),
    ("haval.jolion", "Haval", "Jolion", "J", "ice", "listed"), ("chery.tiggo-4-pro", "Chery", "Tiggo 4 Pro", "J", "ice", "unknown"),
    ("geely.coolray", "Geely", "Coolray", "J", "ice", "unknown"), ("evolute.i-pro", "Evolute", "i-Pro", "C", "bev", "listed"),
    ("belgee.x50", "Belgee", "X50", "J", "ice", "unknown"), ("toyota.camry", "Toyota", "Camry", "D", "hev", "not_listed"),
]
AGGS = [("yandex", "Яндекс Go"), ("maxim", "Максим"), ("indrive", "inDrive"), ("didi", "DiDi"),
        ("citymobil", "Ситимобил"), ("vezet", "Везёт")]
ORGS = ["autostat", "meft", "businesstat", "raex", "sberindex", "mintrans", "rosstat", "yandex"]

DIM_VOCAB = {
    "basis": ["permits", "trips", "official"], "stat": ["avg", "median"], "legal_form": ["selfemployed", "ie", "legal"],
    "powertrain": ["ice", "hev", "bev", "cng"], "vehicle_class": ["B", "C", "D", "J"], "fuel": ["ai95", "dt"],
    "tariff": ["home", "fast_charge"], "charger_type": ["ac", "dc"], "position": ["fleet_leasing", "selfemployed"],
    "scenario": ["base", "pess", "opt"], "segment": ["passenger_cars", "taxi"], "program": ["fleet_renewal", "ev", "leasing"],
    "cost_item": ["fuel", "depreciation", "leasing_interest", "insurance", "maintenance", "tires", "labor", "other"],
    "topic": ["localization", "permits", "medical_waybill", "ev", "tariffs"],
    "age_band": ["0-3", "3-5", "5+"], "year_band": ["2010-2014", "2015-2019", "2020-2022", "2023-2025"],
    "aggregator": [a for a, _ in AGGS], "org": ["autostat", "meft", "businesstat"],
    "make": sorted({m[0].split(".")[0] for m in MODELS}),
}

# Показатели с «экстенсивными» значениями (растут с размером территории), хотя additive=false
EXTENSIVE_UNITS = {"поездок/сутки", "пассажиров/сутки", "водителей", "автомобилей", "записей", "разрешений", "млрд руб.",
                   "млн руб.", "млн поездок", "организаций", "перевозчиков", "станций", "договоров", "контрактов",
                   "млрд руб. с НДС", "тыс. чел."}

BASE = {  # национальная величина: за 2025 год (interval) или на конец 2025 (point)
    "mkt.turnover": 480, "mkt.turnover_external": 450, "mkt.trips": 2100, "mkt.trips_per_workday": 5.4e6,
    "mkt.trips_per_day_avg": 5.8e6, "mkt.avg_check": 640, "mkt.taxi_cpi": 9.5, "mkt.seasonality_index": 100,
    "mkt.yandex_ridetech_gtv": 2100, "mkt.yandex_ridetech_revenue": 330, "mkt.yandex_ridetech_ebitda": 70,
    "mkt.trips_per_1000": 14000, "mkt.employment": 900, "mkt.idle_fleet_share": 18,
    "prt.carriers_records": 57000, "prt.dispatch_services_records": 3200, "prt.drivers_admitted": 1300000,
    "flt.vehicle_records": 1050000, "flt.permits_active": 820000, "flt.vehicles_permitted": 780000,
    "flt.vehicles_on_line": 470000, "flt.vehicles_regional_registry": 790000, "flt.avg_age": 5.4,
    "flt.localized_share": 38, "flt.vehicles_per_1000": 6.5, "ele.ev_share": 2.1,
    "ren.permits_issued": 310000, "ren.permits_cancelled": 240000, "ren.first_permit_new_vehicles": 95000,
    "ren.retirement": 210000, "ren.retirement_rate": 26, "ren.renewal_rate": 22,
    "ren.localization_list_models": 160, "ren.localization_list_makes": 40, "ren.leasing_new_business": 90,
    "eco.key_rate": 16, "eco.fuel_price": 62, "eco.electricity_price": 6.4, "eco.osago_price": 14500,
    "eco.leasing_rate": 21, "eco.annual_mileage": 85, "reg.localization_deadline_year": 2028,
    "fct.fleet": 780000, "fct.retirement": 210000, "fct.new_vehicle_demand": 180000, "fct.localized_share": 38,
    "fct.ev_share": 2.1, "fct.avg_age": 5.4, "fct.trips": 2100, "fct.market_turnover": 480,
    "ele.charging_points": 12000,
}
SEASON = [0.23, 0.25, 0.26, 0.26]
QUARTERS = ["2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q1", "2026Q2", "2026Q3"]
QEND = {"2025Q1": "2025-03-31", "2025Q2": "2025-06-30", "2025Q3": "2025-09-30", "2025Q4": "2025-12-31",
        "2026Q1": "2026-03-31", "2026Q2": "2026-06-30", "2026Q3": "2026-09-30"}
TAXI_INTENSITY = {"RU-MOW": 3.0, "RU-SPE": 2.0, "RU-MOS": 1.3, "RU-TA": 1.3, "RU-KDA": 1.4, "RU-SVE": 1.2}


def _round(v: float) -> float:
    a = abs(v)
    if a >= 1000:
        return float(round(v))
    if a >= 10:
        return round(v, 1)
    return round(v, 2)


def _seed(*parts) -> int:
    return int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


class Gen:
    def __init__(self, root: Path, catalog: list[dict], cities: list[dict]):
        self.rng = random.Random(20261217)
        self.catalog = catalog
        self.cities = cities
        self.rows: list[dict] = []
        self.sources = [{"source_id": f"syn.demo-{i:02d}", "url": f"https://example.org/synthetic/{i}",
                         "org": "Синтетика", "title": f"Синтетический документ №{i}", "doc_type": "отчёт",
                         "published": f"2026-{1 + i % 9:02d}-{1 + i % 27:02d}", "checked": "2026-12-17",
                         "access": "открыт", "primary": "первичный" if i % 3 else "вторичный", "license": "",
                         "archive_url": "", "raw_path": "", "sha256": "", "notes": "СИНТЕТИКА"} for i in range(1, 25)]
        tot = sum(r["population_2026"] for r in REGIONS)
        w = {r["geo_code"]: r["population_2026"] / tot * TAXI_INTENSITY.get(r["geo_code"], 1.0) for r in REGIONS}
        s = sum(w.values())
        self.w = {k: v / s * 0.92 for k, v in w.items()}
        self.pop = {r["geo_code"]: r["population_2026"] for r in REGIONS}
        self.cov_cache: dict = {}

    # --- выбор территорий ---------------------------------------------------------------------------------------
    def geos(self, ind: dict, level: str):
        core = ind["priority"] == "core"
        rng = random.Random(_seed(ind["id"], level))
        if level == "country":
            return [("RU", 1.0, 0.0)]
        if level == "world":
            return [("WORLD", 1.0, 0.0)]
        if level == "region":
            frac = 0.55 if core else 0.3
            ordered = sorted(REGIONS, key=lambda r: -r["population_2026"])
            out = []
            for i, r in enumerate(ordered):
                if i < 12 or rng.random() < frac:
                    out.append((r["geo_code"], self.w[r["geo_code"]], rng.uniform(-0.05, 0.05)))
            return out
        if level == "city":
            frac = 0.6 if core else 0.25
            out = []
            for c in self.cities:
                if c["is_federal_city"]:
                    continue
                if rng.random() < frac or c["name_ru"] in ("Екатеринбург", "Нижний Тагил", "Казань"):
                    rp = self.pop[c["region_code"]]
                    sh = 0.9 * c["population_2026"] / rp if rp else 0.1
                    out.append((c["geo_code"], self.w[c["region_code"]] * min(sh, 0.9), rng.uniform(-0.05, 0.05)))
            return out
        return []

    # --- разрезы ------------------------------------------------------------------------------------------------
    def dims_list(self, ind: dict, level: str):
        keys = ind["dims"]
        if not keys:
            return [("", 1.0)]
        rng = random.Random(_seed(ind["id"], "dims"))
        limit = 3 if level == "country" else 2
        options = []
        for k in sorted(keys):
            if k == "model":
                continue
            if k == "make" and "model" in keys:
                continue
            if k == "org":
                vals = (["autostat", "meft", "businesstat", "raex"] if ind["id"].endswith("_external")
                        else ["autostat"])
            elif k == "make":
                vals = DIM_VOCAB["make"][:8]
            elif k == "basis":
                vals = ["permits"] if ind["block"] == "flt" else ["trips", "official"]
            elif k == "aggregator":
                vals = DIM_VOCAB["aggregator"][:4]
            elif k == "stat":
                vals = ["avg"]
            elif k == "powertrain" and ind["id"].startswith(("flt.", "ele.")):
                vals = ["ice", "hev", "bev", "cng"]
            else:
                vals = DIM_VOCAB.get(k, ["x"])
            options.append((k, vals))
        if "model" in keys:
            options.append(("model", [m[0] for m in MODELS[:8]]))
        # декартово произведение с ограничением числа
        combos = [([], 1.0)]
        for k, vals in options:
            if k == "model":
                nxt = []
                for parts, sh in combos:
                    for mid in vals:
                        mk = mid.split(".")[0]
                        p = list(parts)
                        if "make" in keys:
                            p.append(("make", mk))
                        p.append(("model", mid))
                        nxt.append((p, sh))
                combos = nxt
                continue
            vals = vals if (level == "country" or len(vals) <= limit) else vals[:limit]
            nxt = []
            n = len(vals)
            if k in ("scenario", "position", "aggregator", "make", "age_band", "year_band", "legal_form",
                     "powertrain", "vehicle_class", "program", "cost_item", "segment", "topic", "tariff",
                     "charger_type", "fuel"):
                raw = [rng.random() + 0.3 for _ in vals]
                tot = sum(raw)
                shares = [x / tot * 0.97 for x in raw]
                if k in ("scenario", "position"):
                    shares = [1.0] * n
            else:
                shares = [1.0] * n
            for parts, sh in combos:
                for v, s in zip(vals, shares):
                    nxt.append((parts + [(k, v)], sh * s))
            combos = nxt
        if "model" in keys:  # доли по моделям
            combos = [(p, sh / 8 * 1.0) for p, sh in combos]
        res = []
        for parts, sh in combos:
            res.append((";".join(f"{k}={v}" for k, v in sorted(parts)), sh))
        cap = 14 if level == "country" else 6
        return res[:cap]

    # --- периоды ------------------------------------------------------------------------------------------------
    def periods(self, ind: dict):
        pt, per = ind["period_type"], ind["periodicity"]
        out = []
        if ind["id"].startswith("fct."):
            return [(str(y), y - 2025 + 0.0) for y in range(2025, 2031)]
        if pt == "interval":
            if "year" in per:
                out.append(("2025", None))
            if "quarter" in per:
                out += [(q, i) for i, q in enumerate(QUARTERS)]
        else:
            if "date" in per:
                out += [(QEND[q], i) for i, q in enumerate(QUARTERS)]
            elif "year" in per:
                out.append(("2025", 3))
        return out

    # --- значения -----------------------------------------------------------------------------------------------
    def base_value(self, ind: dict) -> float:
        if ind["id"] in BASE:
            return BASE[ind["id"]]
        u = ind["unit"]
        b = ind.get("bounds") or [None, None]
        h = _seed(ind["id"]) % 1000 / 1000
        if "%" in u:
            return 8 + 40 * h
        if u.startswith("руб./") or u == "руб.":
            return 300 + 5000 * h
        if "млрд" in u:
            return 20 + 400 * h
        if "млн" in u:
            return 100 + 4000 * h
        if u in ("лет",):
            return 3 + 4 * h
        return 5000 + 600000 * h

    def make_source(self, ind: dict, kind: str, rng: random.Random):
        base = _seed(ind["id"]) % len(self.sources)
        n = 1 if kind in ("факт", "гипотеза") else rng.choice([2, 3])
        ids = [self.sources[(base + k * 5) % len(self.sources)]["source_id"] for k in range(n)]
        return ";".join(ids)

    def run(self):
        for ind in self.catalog:
            if ind["id"].startswith(("eco.tco_", "prt.aggregator_presence")):
                continue
            self.gen_indicator(ind)
        self.gen_presence()
        self.gen_tco()
        return self.rows

    def gen_indicator(self, ind: dict):
        rng = random.Random(_seed(ind["id"], "series"))
        base = self.base_value(ind)
        extensive = ind["additive"] or ind["unit"] in EXTENSIVE_UNITS
        bounds = ind.get("bounds") or [None, None]
        periods = self.periods(ind)
        if not periods:
            return
        is_fct = ind["id"].startswith("fct.")
        funnel_mul = {"flt.vehicle_records": 1.0}
        for level in ind["geo_levels"]:
            if level == "fd":
                continue
            for geo, share, gdelta in self.geos(ind, level):
                for dims, dshare in self.dims_list(ind, level):
                    g = rng.uniform(-0.02, 0.16) + gdelta
                    factor_geo = 1.0
                    if extensive:
                        level_val = base * share * dshare
                    else:
                        level_val = base * dshare if dshare < 1.0 and ind["dims"] else base
                        level_val *= 1.0 if level in ("country", "world") else rng.uniform(0.75, 1.3)
                    # доли внутри разреза для интенсивных величин не делим
                    if not extensive and dims:
                        level_val = base * rng.uniform(0.8, 1.2)
                    for period, t in periods:
                        miss = 0.04 if level in ("country", "world") else 0.14
                        if t is not None and not is_fct and t < 1:
                            miss += 0.1
                        if rng.random() < miss and not is_fct:
                            continue
                        val = self.time_value(ind, level_val, g, period, t, rng, extensive, is_fct, dims)
                        if val is None:
                            continue
                        self.emit(ind, period, geo, dims, val, level, rng, bounds)

    def time_value(self, ind, level_val, g, period, t, rng, extensive, is_fct, dims):
        noise = 1 + rng.uniform(-0.01, 0.01)
        if is_fct:
            y = int(period) - 2025
            scen = dict(p.split("=") for p in dims.split(";") if p).get("scenario", "base")
            spread = {"base": 0.0, "pess": -0.04, "opt": 0.05}[scen]
            if ind.get("scenario_order") == "desc":
                spread = -spread
            trend = 1 + (g if scen == "base" else g) * 0.5 * y
            if ind["id"] in ("fct.localized_share", "fct.ev_share"):
                trend = 1 + 0.18 * y
            return level_val * trend * (1 + spread * y) * noise
        if ind["period_type"] == "interval":
            if t is None:  # годовое значение 2025
                return level_val * noise
            q = int(t) % 4
            yr = 1 + g * (int(t) // 4)
            if extensive:
                return level_val * SEASON[q] * yr * (1 + 0.02 * (t % 4)) * noise
            return level_val * (1 + 0.01 * (t - 3) + g * 0.2 * (t - 3) / 4) * noise
        # point
        return level_val * (1 + g * (t - 3) / 4) * noise

    def emit(self, ind, period, geo, dims, val, level, rng, bounds):
        allowed = ind["allowed_kinds"]
        weights = {"факт": 55, "расчёт": 15, "оценка": 25, "гипотеза": 5}
        kinds = [k for k in allowed]
        kind = rng.choices(kinds, [weights[k] for k in kinds])[0]
        if ind["id"].startswith(("flt.", "ren.")) and level == "region" and "оценка" in allowed and rng.random() < 0.4:
            kind = "оценка"
        lo_b, hi_b = bounds
        if lo_b is not None:
            val = max(val, lo_b)
        if hi_b is not None:
            val = min(val, hi_b)
        # явная строка «нет данных»
        if rng.random() < 0.015:
            self.rows.append({"indicator_id": ind["id"], "period": period, "geo_code": geo, "dims": dims, "value": "",
                              "value_min": "", "value_max": "", "unit": ind["unit"], "kind": "", "confidence": "",
                              "method_id": "", "source_id": "syn.demo-03", "source_page": "", "as_of": "2026-12-10",
                              "notes": "нет данных: синтетическая причина (портал закрыт)"})
            return
        v = _round(val)
        if ind["unit"] in ("год",):
            v = float(round(val))
        lo = hi = ""
        notes = ""
        method = ""
        page = ""
        if kind == "оценка":
            method = "synthetic.demo"
            a, b = rng.uniform(0.04, 0.2), rng.uniform(0.04, 0.25)
            lo_v, hi_v = _round(val * (1 - a)), _round(val * (1 + b))
            if lo_b is not None:
                lo_v = max(lo_v, lo_b)
            if hi_b is not None:
                hi_v = min(hi_v, hi_b)
            lo_v, hi_v = min(lo_v, v), max(hi_v, v)
            lo, hi = lo_v, hi_v
        elif kind == "расчёт":
            method = "synthetic.demo"
        elif kind == "факт":
            page = rng.choice(["с. 12", "таблица 3", "текст", "с. 37", "раздел 2"])
            if rng.random() < 0.08:
                notes = "около"
        if v == 0:
            notes = "ноль подтверждён"
        conf = rng.choices(["высокая", "средняя", "низкая"], [40, 40, 20] if kind != "оценка" else [15, 50, 35])[0]
        self.rows.append({"indicator_id": ind["id"], "period": period, "geo_code": geo, "dims": dims, "value": v,
                          "value_min": lo, "value_max": hi, "unit": ind["unit"], "kind": kind, "confidence": conf,
                          "method_id": method, "source_id": self.make_source(ind, kind, rng), "source_page": page,
                          "as_of": "2026-12-10", "notes": notes})

    def gen_presence(self):
        ind = next((i for i in self.catalog if i["id"] == "prt.aggregator_presence"), None)
        if not ind:
            return
        rng = random.Random(_seed("presence"))
        prob = {"yandex": 1.0, "maxim": 0.85, "indrive": 0.8, "didi": 0.55, "citymobil": 0.5, "vezet": 0.35}
        for c in self.cities:
            if c["is_federal_city"]:
                continue
            for a, _ in AGGS:
                v = 1 if rng.random() < prob[a] else 0
                for period in ("2025-12-31", "2026-09-30"):
                    self.rows.append({
                        "indicator_id": ind["id"], "period": period, "geo_code": c["geo_code"], "dims": f"aggregator={a}",
                        "value": v, "value_min": "", "value_max": "", "unit": ind["unit"], "kind": "факт",
                        "confidence": "средняя", "method_id": "", "source_id": "syn.demo-05", "source_page": "сайт",
                        "as_of": "2026-12-10", "notes": "ноль подтверждён" if v == 0 else ""})

    def gen_tco(self):
        by_id = {i["id"]: i for i in self.catalog}
        if "eco.tco_per_km" not in by_id:
            return
        rng = random.Random(_seed("tco"))
        items = DIM_VOCAB["cost_item"]
        for m in MODELS[:8]:
            mid, _mk, _nm, _cl, pt, _loc = m
            for position in ("fleet_leasing", "selfemployed"):
                for date in ("2025-12-31", "2026-09-30"):
                    parts = {it: rng.uniform(0.6, 9.0) * (1.4 if (it == "fuel" and pt != "bev") else 1) for it in items}
                    if position == "selfemployed":
                        parts["leasing_interest"] = 0.0
                        parts["labor"] = 0.0
                    parts = {k: round(v, 3) for k, v in parts.items()}
                    total = round(sum(parts.values()), 3)
                    dims_base = {"model": mid, "position": position, "powertrain": pt}
                    for k, v in parts.items():
                        self.tco_row("eco.tco_by_item", date, dict(dims_base, cost_item=k), v, by_id, rng)
                    self.tco_row("eco.tco_per_km", date, dims_base, total, by_id, rng)
                    mileage = 85000 if position == "fleet_leasing" else 60000
                    self.tco_row("eco.tco_monthly", date, dims_base, round(total * mileage / 12), by_id, rng)

    def tco_row(self, ind_id, date, dims, v, by_id, rng):
        ind = by_id.get(ind_id)
        if not ind:
            return
        d = ";".join(f"{k}={dims[k]}" for k in sorted(dims))
        z = v == 0
        lo = round(v * 0.9, 3) if v else 0.0
        hi = round(v * 1.12, 3) if v else 0.0
        self.rows.append({"indicator_id": ind_id, "period": date, "geo_code": "RU", "dims": d, "value": v,
                          "value_min": lo, "value_max": hi, "unit": ind["unit"], "kind": "оценка",
                          "confidence": "средняя", "method_id": "synthetic.demo", "source_id": "syn.demo-07;syn.demo-08",
                          "source_page": "", "as_of": "2026-12-10", "notes": "ноль подтверждён" if z else ""})


def _regulations() -> list[dict]:
    rows = []
    specs = [("fz-116-2025", "federal", "RU", "localization", "ФЗ", "Синтетический закон о локализации парка такси", "действует", "2025-05-23", "2025-09-01"),
             ("fz-580-demo", "federal", "RU", "permits", "ФЗ", "Синтетический закон о разрешениях", "действует", "2024-08-01", "2025-03-01"),
             ("pp-719-demo", "federal", "RU", "localization", "ПП РФ", "Синтетическое постановление о перечне моделей", "действует", "2025-07-01", "2025-09-01"),
             ("fz-demo-ev", "federal", "RU", "ev", "проект", "Синтетический проект о зарядной инфраструктуре", "проект", "", ""),
             ("mow-demo-1", "regional", "RU-MOW", "tariffs", "постановление субъекта", "Синтетическая норма о тарифах Москвы", "действует", "2026-01-10", "2026-02-01"),
             ("spe-demo-1", "regional", "RU-SPE", "permits", "закон субъекта", "Синтетическая норма о разрешениях СПб", "принят, не вступил", "2026-09-01", "2027-01-01"),
             ("sve-demo-1", "regional", "RU-SVE", "medical_waybill", "приказ субъекта", "Синтетическая норма о путевых листах", "действует", "2025-11-15", "2026-01-01"),
             ("kgd-demo-1", "regional", "RU-KGD", "localization", "постановление субъекта", "Синтетический переходный срок: Калининград", "действует", "2025-09-01", "2028-03-01"),
             ("fea-demo-1", "regional", "RU-PRI", "localization", "постановление субъекта", "Синтетический переходный срок: Дальний Восток", "действует", "2025-09-01", "2030-03-01"),
             ("ekb-demo-1", "municipal", "RU-SVE.ekaterinburg", "color_marking", "муниципальный акт", "Синтетическая норма об окраске в Екатеринбурге", "утратил силу", "2022-01-01", "2022-03-01")]
    for n, (nid, lvl, geo, topic, dt, title, status, adopted, eff) in enumerate(specs, start=1):
        rows.append({"norm_id": nid, "level": lvl, "geo_code": geo, "topic": topic, "doc_type": dt, "doc_number": "",
                     "title": title, "adopted": adopted, "effective_from": eff, "effective_to": "", "status": status,
                     "summary": "Синтетическая запись для проверки ленты норм. Не является реальным документом.",
                     "source_id": f"syn.demo-{n:02d}", "as_of": "2026-12-10", "notes": "СИНТЕТИКА"})
    return rows


def load_catalog_yaml(root: Path) -> list[dict]:
    import yaml  # noqa: PLC0415
    data = yaml.safe_load((root / "data" / "indicators.yml").read_text(encoding="utf-8"))
    return data["indicators"]


def make_dataset(root: Path, topo: dict | None = None) -> dict:
    """Синтетический набор в том же виде, что и реальный (atlas_data.load_real)."""
    catalog = load_catalog_yaml(root)
    stub = topo is None
    topo = topo or stub_topology()
    cent = topo_centroids(topo)
    cities = load_cities_r0(root)
    rng = random.Random(7)
    for c in cities:
        lon, lat = cent.get(c["region_code"], (60.0, 60.0))
        c["lon"] = round(lon + (0 if c["is_federal_city"] else rng.uniform(-1.5, 1.5)), 4)
        c["lat"] = round(lat + (0 if c["is_federal_city"] else rng.uniform(-1.0, 1.0)), 4)
    gen = Gen(root, catalog, cities)
    rows = gen.run()
    vehicles = [{"model_id": m[0], "make_id": m[0].split(".")[0], "make_name": m[1], "model_name": m[2],
                 "vehicle_class": m[3], "powertrain": m[4], "localization_status": m[5]} for m in MODELS]
    aggs = [{"aggregator_id": a, "name_ru": n, "brand": n, "entity_type": "агрегатор"} for a, n in AGGS]
    methodology = [("synthetic", "# Синтетическая методика\n\nДанные сгенерированы `pipeline/synthetic.py` случайным образом "
                    "и не имеют отношения к рынку. method_id: synthetic.demo\n")]
    return {"synthetic": True, "map_stub": stub, "catalog": catalog, "rows": rows, "sources": gen.sources,
            "federal_districts": [{"geo_code": c, "name_ru": n} for c, n in FDS], "regions": REGIONS, "cities": cities,
            "vehicles": vehicles, "aggregators": aggs, "regulations": _regulations(), "topo": topo,
            "methodology": methodology, "data_as_of": "2026-12-17"}


def write_published(ds: dict, root: Path) -> None:
    """Записывает синтетику в раскладку репозитория (для проверки режима реальных данных на временном каталоге)."""
    def w(path: Path, cols, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as f:
            wr = csv.writer(f, lineterminator="\n")
            wr.writerow(cols)
            for r in rows:
                wr.writerow([("" if r.get(c) is None else r.get(c)) for c in cols])

    pub, ref = root / "data" / "published", root / "data" / "reference"
    w(pub / "indicators.csv", INDICATOR_COLUMNS, ds["rows"])
    w(pub / "sources.csv", SOURCE_COLUMNS, ds["sources"])
    w(pub / "regulations.csv", REGULATION_COLUMNS, ds["regulations"])
    (pub / "catalog.json").write_text(json.dumps({"version": 1, "indicators": ds["catalog"]}, ensure_ascii=False),
                                      encoding="utf-8")
    w(ref / "federal_districts.csv", FD_COLUMNS, ds["federal_districts"])
    w(ref / "regions.csv", REGION_COLUMNS, ds["regions"])
    w(ref / "cities.csv", CITY_COLUMNS, ds["cities"])
    w(ref / "vehicles.csv", VEHICLE_COLUMNS, ds["vehicles"])
    w(ref / "aggregators.csv", AGGREGATOR_COLUMNS, ds["aggregators"])
    (root / "maps").mkdir(exist_ok=True)
    (root / "maps" / "regions.topo.json").write_text(json.dumps(ds["topo"], ensure_ascii=False), encoding="utf-8")
    (root / "methodology").mkdir(exist_ok=True)
    for mid, text in ds["methodology"]:
        (root / "methodology" / f"{mid}.md").write_text(text, encoding="utf-8")
