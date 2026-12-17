"""Единый источник констант конвейера: столбцы, enum'ы, регулярные выражения (CONTRACTS.md §2–§8, §12).

Только стандартная библиотека. Остальные модули и tests/check_repo.py импортируют константы отсюда.
"""
from __future__ import annotations

import re
from datetime import date

# ── Пути относительно корня репозитория ─────────────────────────────────────────
CATALOG_YAML = "data/indicators.yml"
CATALOG_JSON = "data/published/catalog.json"
DATAPACKAGE = "data/datapackage.json"
STAGING_DIR = "data/staging"
PUBLISHED_DIR = "data/published"
REFERENCE_DIR = "data/reference"
REGISTRY_DIR = "sources/registry"
METHODOLOGY_DIR = "methodology"
SNAPSHOTS_DIR = "snapshots"
REGULATIONS_STAGING = "regulations.csv"  # единственный staging-файл со схемой §6

# ── Столбцы (§2, §6, §7.2, §8) ───────────────────────────────────────────────────
INDICATOR_COLUMNS = [
    "indicator_id", "period", "geo_code", "dims", "value", "value_min", "value_max", "unit",
    "kind", "confidence", "method_id", "source_id", "source_page", "as_of", "notes",
]
REGULATION_COLUMNS = [
    "norm_id", "level", "geo_code", "topic", "doc_type", "doc_number", "title", "adopted",
    "effective_from", "effective_to", "status", "summary", "source_id", "as_of", "notes",
]
SOURCE_COLUMNS = [
    "source_id", "url", "org", "title", "doc_type", "published", "checked", "access", "primary",
    "license", "archive_url", "raw_path", "sha256", "notes",
]
REFERENCE_COLUMNS = {
    "federal_districts.csv": ["geo_code", "name_ru", "source_id", "notes"],
    "regions.csv": ["geo_code", "iso_official", "name_ru", "name_short", "subject_type", "fd_code", "oktmo",
                    "okato", "population_2025", "population_2026", "population_source_id", "on_map",
                    "capital_geo_code", "notes"],
    "cities.csv": ["geo_code", "name_ru", "region_code", "is_federal_city", "oktmo", "lat", "lon",
                   "population_2025", "population_2026", "pop_group", "population_source_id", "notes"],
    "vehicles.csv": ["model_id", "make_id", "make_name", "model_name", "aliases", "vehicle_class", "powertrain",
                     "brand_country", "assembly_in_ru", "localization_status", "localization_listed_from",
                     "localization_source_id", "notes"],
    "aggregators.csv": ["aggregator_id", "name_ru", "brand", "entity_type", "legal_name", "inn", "ogrn",
                        "parent_group", "website", "source_id", "notes"],
}
# Ключевой столбец справочников (для проверки ссылок из данных)
REFERENCE_KEYS = {
    "federal_districts.csv": "geo_code", "regions.csv": "geo_code", "cities.csv": "geo_code",
    "vehicles.csv": "model_id", "aggregators.csv": "aggregator_id",
}

# ── Enum'ы ───────────────────────────────────────────────────────────────────────
KINDS = ["факт", "расчёт", "оценка", "гипотеза"]
CONFIDENCES = ["высокая", "средняя", "низкая"]
BLOCKS = ["mkt", "prt", "flt", "ren", "eco", "ele", "reg", "fct"]
PERIOD_TYPES = ["point", "interval"]
PERIODICITIES = ["year", "quarter", "month", "range", "date"]
GEO_LEVELS = ["country", "fd", "region", "city", "world"]
PRIORITIES = ["core", "extended"]
SCENARIO_ORDERS = ["asc", "desc"]
CATALOG_FIELDS = [
    "id", "block", "section", "name_ru", "definition", "unit", "period_type", "periodicity", "allowed_kinds",
    "geo_levels", "dims", "additive", "bounds", "kpi", "map", "priority", "invariants",
]  # + scenario_order только у fct.*
SOURCE_DOC_TYPES = ["отчёт", "финотчётность", "пресс-релиз", "статья СМИ", "НПА", "набор данных", "реестр",
                    "сайт компании", "презентация", "справочник", "другое"]
SOURCE_ACCESS = ["открыт", "частично", "заблокирован", "платный"]
SOURCE_PRIMARY = ["первичный", "вторичный"]
REG_LEVELS = ["federal", "regional", "municipal"]
REG_TOPICS = ["localization", "permits", "registry", "insurance", "medical_waybill", "driver_requirements",
              "color_marking", "aggregators", "self_employed", "subsidies", "social_taxi", "ev", "tariffs", "other"]
REG_DOC_TYPES = ["ФЗ", "указ", "ПП РФ", "приказ", "закон субъекта", "постановление субъекта", "приказ субъекта",
                 "муниципальный акт", "проект", "другое"]
REG_STATUSES = ["действует", "принят, не вступил", "проект", "утратил силу", "приостановлен"]

# ── Разрезы (§4.3) ───────────────────────────────────────────────────────────────
DIMS_CLOSED = {
    "basis": ["bank_cards", "official", "calc", "trips", "turnover", "gtv", "records", "permits", "vehicles"],
    "stat": ["avg", "median", "min", "max"],
    "legal_form": ["selfemployed", "ie", "legal"],
    "powertrain": ["ice", "hev", "phev", "erev", "bev", "cng", "lpg"],
    "vehicle_class": ["A", "B", "C", "D", "E", "J", "M"],
    "fuel": ["ai92", "ai95", "dt", "lpg"],
    "tariff": ["home", "fast_charge"],
    "charger_type": ["ac", "dc"],
    "position": ["fleet_leasing", "selfemployed"],
    "scenario": ["base", "pess", "opt"],
    "segment": ["passenger_cars", "taxi"],
    "program": ["fleet_renewal", "ev", "leasing", "other"],
    "cost_item": ["fuel", "energy", "fleet_renewal", "depreciation", "leasing_interest", "insurance", "maintenance",
                  "tires", "labor", "it_commission", "medical_waybill", "parking", "taxes", "other"],
    "payer": ["individuals", "legal"],
    "topic": REG_TOPICS,
}
DIMS_PATTERN = {  # закрытые словари, заданные шаблоном
    "age_band": re.compile(r"^(\d+-\d+|\d+\+)$"),
    "year_band": re.compile(r"^(\d{4}-\d{4}|\d{4})$"),
}
DIMS_OPEN = {  # открытые словари: проверяется формат id (наличие в справочнике — отдельно)
    "make": re.compile(r"^[a-z0-9][a-z0-9-]*$"),
    "model": re.compile(r"^[a-z0-9][a-z0-9-]*\.[a-z0-9][a-z0-9.-]*$"),
    "aggregator": re.compile(r"^[a-z0-9][a-z0-9-]*$"),
    "org": re.compile(r"^[a-z0-9-]+$"),
}
# ключ разреза → (файл справочника, столбец) для открытых словарей
DIMS_REFERENCE = {"make": ("vehicles.csv", "make_id"), "model": ("vehicles.csv", "model_id"),
                  "aggregator": ("aggregators.csv", "aggregator_id")}

# ── Регулярные выражения ─────────────────────────────────────────────────────────
RE_INDICATOR_ID = re.compile(r"^(mkt|prt|flt|ren|eco|ele|reg|fct)\.[a-z0-9_]+$")
RE_YEAR = re.compile(r"^\d{4}$")
RE_QUARTER = re.compile(r"^(\d{4})Q([1-4])$")
RE_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RE_RANGE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])\.\.(\d{4})-(0[1-9]|1[0-2])$")
RE_DATE_LOOSE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")  # ГГГГ[-ММ[-ДД]]
RE_GEO_COUNTRY = re.compile(r"^RU$")
RE_GEO_WORLD = re.compile(r"^WORLD$")
RE_GEO_FD = re.compile(r"^FD-[A-Z]{3}$")
RE_GEO_REGION = re.compile(r"^RU-[A-Z]{2,3}$")
RE_GEO_CITY = re.compile(r"^RU-[A-Z]{2,3}\.[a-z0-9-]+$")
RE_SOURCE_ID = re.compile(r"^[a-z0-9]+\.[a-z0-9][a-z0-9-]{1,60}$")
RE_METHOD_ID = re.compile(r"^[a-z0-9_]+\.[a-z0-9][a-z0-9_-]*$")
RE_NORM_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,60}$")
RE_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")
RE_SNAPSHOT = re.compile(r"^\d{4}Q[1-4]$")
RE_URL = re.compile(r"^https?://\S+$")

# ── Текстовые метки (ключевые слова из контракта) ───────────────────────────────
NO_DATA_PREFIX = "нет данных:"
ZERO_CONFIRMED = "ноль подтверждён"
ONE_METHOD = "один метод"
JUMP_CHECKED = "скачок проверен"
I2_TOLERANCE = 1.005
I3_JUMP = 0.5


# ── Функции разбора ──────────────────────────────────────────────────────────────
def valid_date(s: str) -> bool:
    """ГГГГ-ММ-ДД, реальная календарная дата."""
    if not RE_DATE.match(s):
        return False
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def period_kind(period: str) -> str | None:
    """Гранулярность периода: year | quarter | month | date | range; None — неверный формат (§3)."""
    if RE_YEAR.match(period):
        return "year"
    if RE_QUARTER.match(period):
        return "quarter"
    if RE_MONTH.match(period):
        return "month"
    if RE_DATE.match(period):
        return "date" if valid_date(period) else None
    m = RE_RANGE.match(period)
    if m:
        start, end = (int(m[1]), int(m[2])), (int(m[3]), int(m[4]))
        return "range" if start <= end else None
    return None


def period_allowed(period_type: str, periodicity: list[str], kind: str) -> bool:
    """Допустима ли гранулярность kind для показателя (§3).

    point: date, month, year (quarter и range запрещены); month допустим, если у показателя разрешены
    `date` или `month` («дата неизвестна точнее месяца → YYYY-MM»).
    interval: year, quarter, month, range (date запрещён).
    """
    if period_type == "point":
        if kind == "year":
            return "year" in periodicity
        if kind == "date":
            return "date" in periodicity
        if kind == "month":
            return "date" in periodicity or "month" in periodicity
        return False
    if period_type == "interval":
        return kind in ("year", "quarter", "month", "range") and kind in periodicity
    return False


def geo_level(code: str) -> str | None:
    """Уровень территории по формату кода (§4.1); None — неверный формат."""
    if RE_GEO_COUNTRY.match(code):
        return "country"
    if RE_GEO_WORLD.match(code):
        return "world"
    if RE_GEO_FD.match(code):
        return "fd"
    if RE_GEO_REGION.match(code):
        return "region"
    if RE_GEO_CITY.match(code):
        return "city"
    return None


def quarter_bucket(period: str) -> str | None:
    """Корзина `b` для point-периода: квартал, содержащий дату; YYYY → YYYYQ4 (§11.1)."""
    k = period_kind(period)
    if k == "year":
        return f"{period}Q4"
    if k == "quarter":
        return period
    if k == "month":
        return f"{period[:4]}Q{(int(period[5:7]) - 1) // 3 + 1}"
    if k == "date":
        return f"{period[:4]}Q{(int(period[5:7]) - 1) // 3 + 1}"
    return None


def parse_dims(dims: str) -> list[tuple[str, str]] | None:
    """`k=v;k=v` → [(k, v)]; пустая строка → []; неверный формат → None."""
    if dims == "":
        return []
    out = []
    for part in dims.split(";"):
        if part.count("=") != 1:
            return None
        k, v = part.split("=")
        if not k or not v or not re.match(r"^[a-z_]+$", k) or not re.match(r"^[A-Za-z0-9_.\-+]+$", v):
            return None
        out.append((k, v))
    return out
