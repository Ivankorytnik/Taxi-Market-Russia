"""Модель «Объём рынка такси РФ» (задача 3a): mkt.turnover и prt.aggregator_share.

Методика — methodology/market_size.md (формулы и допущения описаны там; константы ниже имеют те же имена).
Входы читаются только из data/published/indicators.csv; результат — data/staging/model_market.csv.
Модель детерминирована: повторный запуск даёт тот же файл.
"""
from __future__ import annotations

from pathlib import Path

from pipeline import io, schema as S

OUT = "data/staging/model_market.csv"
AS_OF = "2026-12-17"  # дата пересчёта (фиксирована для детерминированности)
Q = ("2025Q1", "2025Q2", "2025Q3", "2025Q4")

# ── параметры метода A (источники — methodology/market_size.md) ────────────────────
EILER = "msz.eiler-yandex-view-2026-06"
MENTODAY = "msz.mentoday-yandex-share-2026-01"
# доля такси в GTV Райдтеха, 2025: «более 90%» (Eiler) → [0.90; 1.00], середина 0.95
TAXI_SHARE = {"min": 0.90, "base": 0.95, "max": 1.00}
# доля Яндекса на рынке такси РФ 2025: «~80%» (Eiler); ±5 п.п. — допущение аналитика (только для границ)
YANDEX_SHARE = {"min": 0.75, "base": 0.80, "max": 0.85}  # min/max здесь: доля Яндекса; для оборота роли меняются
# доля заказов вне РФ = значение 2026 − прирост г/г (п.п.), отчёты Яндекса; 4К25 — между 3К25 и 1К26 (допущение)
OUTSIDE_2026 = {"2026Q1": 43.0, "2026Q2": 43.2, "2026Q3": 44.4}
OUTSIDE_YOY_PP = {"2026Q1": 5.0, "2026Q2": 3.5, "2026Q3": 2.1}
# отношение среднего чека вне РФ к чеку в РФ: 1.0 — допущение аналитика (приближение); 0.7 — только верхняя граница
FOREIGN_CHECK_RATIO = {"base": 1.0, "min": 1.0, "max": 0.7}

# ── параметры метода B ────────────────────────────────────────────────────────────
MO_REGISTRY_RECORDS = 118_000  # автомобилей в реестре МО, 1К25 (РИАМО; в notes строки flt.vehicles_on_line)

GTV_SRC = {
    "2025Q1": "mkt.yandex-1q26-press-release", "2025Q2": "mkt.yandex-2q25-press-release",
    "2025Q3": "mkt.yandex-3q25-press-release", "2025Q4": "r0.yandex-4q25-press-release",
}
OUTSIDE_SRC = {"2026Q1": "mkt.yandex-1q26-press-release", "2026Q2": "mkt.habr-yandex-2q26",
               "2026Q3": "r0.yandex-3q26-press-release"}


def fmt(x: float, nd: int = 1) -> str:
    return f"{x:.{nd}f}"


def load_inputs(root: Path) -> dict[tuple[str, str, str, str], dict[str, str]]:
    _, rows = io.read_csv(Path(root) / "data/published/indicators.csv")
    return {(r["indicator_id"], r["period"], r["geo_code"], r["dims"]): r for r in rows}


def need(inp: dict, ind: str, period: str, geo: str, dims: str = "") -> float:
    r = inp.get((ind, period, geo, dims))
    if r is None or r["value"] == "":
        raise SystemExit(f"Нет входа для модели market: {ind} {period} {geo} {dims!r} в data/published/indicators.csv")
    return float(r["value"])


def outside_shares(inp: dict) -> dict[str, dict[str, float]]:
    """Доля заказов Такси Яндекса вне РФ по кварталам 2025 (в долях): base/min/max.
    min/max — границы доли Яндекса-РФ в GTV (min → больше доля вне РФ)."""
    for q, v in OUTSIDE_2026.items():  # входы должны быть в published
        got = need(inp, "mkt.yandex_trips_outside_home_share", q, "WORLD")
        if abs(got - v) > 1e-9:
            raise SystemExit(f"Вход {q}: в published {got}, в модели {v}")
    out = {}
    for q26, y in OUTSIDE_YOY_PP.items():
        q25 = "2025" + q26[4:]
        v = (OUTSIDE_2026[q26] - y) / 100
        out[q25] = {"base": v, "min": v, "max": v}
    lo, hi = out["2025Q3"]["base"], OUTSIDE_2026["2026Q1"] / 100
    out["2025Q4"] = {"base": (lo + hi) / 2, "min": lo, "max": hi}
    return out


def russia_gtv_share(outside: dict[str, float], k: float) -> dict[str, float]:
    """Доля РФ в GTV такси при отношении чека вне РФ к чеку в РФ k (k=1 — доли заказов и GTV равны)."""
    r = {}
    for key, o in outside.items():
        r[key] = (1 - o) / ((1 - o) + o * k)
    return r


def method_a_quarter(inp: dict, q: str, outs: dict[str, dict[str, float]]) -> dict[str, float]:
    """Метод A, квартал 2025: оборот РФ = GTV × доля такси × доля РФ / доля Яндекса. Возвращает base/min/max, млрд руб."""
    gtv = need(inp, "mkt.yandex_ridetech_gtv", q, "WORLD")
    o = outs[q]
    base = gtv * TAXI_SHARE["base"] * russia_gtv_share({"x": o["base"]}, FOREIGN_CHECK_RATIO["base"])["x"] / YANDEX_SHARE["base"]
    # нижняя граница: минимум такси, максимум вне РФ при k=1, максимум доли Яндекса
    lo = gtv * TAXI_SHARE["min"] * russia_gtv_share({"x": o["max"]}, FOREIGN_CHECK_RATIO["min"])["x"] / YANDEX_SHARE["max"]
    # верхняя граница: весь GTV — такси, минимум вне РФ, дешёвые поездки вне РФ (k=0.7), минимум доли Яндекса
    hi = gtv * TAXI_SHARE["max"] * russia_gtv_share({"x": o["min"]}, FOREIGN_CHECK_RATIO["max"])["x"] / YANDEX_SHARE["min"]
    return {"base": base, "min": lo, "max": hi, "gtv": gtv}


def method_b_year(inp: dict) -> dict[str, float]:
    """Метод B: парк × доля на линии × поездок на машину в сутки × 365 × чек, всё по МО/РФ (гипотеза переноса МО→РФ)."""
    fleet = need(inp, "flt.vehicles_permitted", "2026-04", "RU")
    on_line = need(inp, "flt.vehicles_on_line", "2025Q1", "RU-MOS")
    trips_day = need(inp, "mkt.trips_per_day_avg", "2025Q1", "RU-MOS")
    check_mo = need(inp, "mkt.avg_check", "2025Q1", "RU-MOS", "basis=official")
    check_ru = need(inp, "mkt.avg_check", "2025", "RU", "basis=bank_cards")
    season_q1 = need(inp, "mkt.seasonality_index", "2025Q1", "RU", "basis=gtv")
    share_on_line = on_line / MO_REGISTRY_RECORDS
    trips_per_car = trips_day / on_line
    trips_year = fleet * share_on_line * trips_per_car * (100.0 / season_q1) * 365  # поездок в год
    return {"trips_mln": trips_year / 1e6, "min": trips_year * check_mo / 1e9, "max": trips_year * check_ru / 1e9,
            "base": trips_year * (check_mo + check_ru) / 2 / 1e9, "share_on_line": share_on_line,
            "trips_per_car": trips_per_car, "fleet": fleet, "check_mo": check_mo, "check_ru": check_ru}


def compute(root: Path) -> list[dict[str, str]]:
    inp = load_inputs(root)
    outs = outside_shares(inp)
    qa = {q: method_a_quarter(inp, q, outs) for q in Q}
    a_year = {k: sum(qa[q][k] for q in Q) for k in ("base", "min", "max")}
    b = method_b_year(inp)
    lo = min(a_year["min"], b["min"])
    hi = max(a_year["max"], b["max"])
    rows: list[dict[str, str]] = []

    def row(ind, period, geo, dims, value, vmin, vmax, unit, kind, conf, method, src, notes):
        rows.append({"indicator_id": ind, "period": period, "geo_code": geo, "dims": dims,
                     "value": value, "value_min": vmin, "value_max": vmax, "unit": unit, "kind": kind,
                     "confidence": conf, "method_id": method, "source_id": src, "source_page": "",
                     "as_of": AS_OF, "notes": notes})

    gtv_src = ";".join(GTV_SRC[q] for q in Q)
    a_src = ";".join([gtv_src, EILER, *OUTSIDE_SRC.values()])
    b_src = ";".join(["r0.autostat-940-tys-2026-08-06", "r0.riamo-poezdki-mo-2025", "r0.dp-chek-taksi-2026-02-01",
                      "mkt.yandex-1q26-press-release"])
    row("mkt.turnover", "2025", "RU", "", fmt(a_year["base"]), fmt(lo), fmt(hi), "млрд руб.", "оценка", "низкая",
        "market_size.synthesis", f"{a_src};{b_src}",
        f"value — метод A (market_size.gtv-yandex-share) {fmt(a_year['base'])}, сумма кварталов; диапазон — min–max по методам: "
        f"A {fmt(a_year['min'])}–{fmt(a_year['max'])}, B (market_size.fleet-output-check, гипотеза переноса МО→РФ, в value не входит) "
        f"{fmt(b['min'])}–{fmt(b['max'])}. Включая НДС и комиссии агрегаторов. Не равно GTV Яндекса (Д7). "
        "Внешние оценки: Общественный совет 1092, BusinesStat 1590 — см. методику.")
    for q in Q:
        a = qa[q]
        row("mkt.turnover", q, "RU", "", fmt(a["base"]), fmt(a["min"]), fmt(a["max"]), "млрд руб.", "оценка", "низкая",
            "market_size.gtv-yandex-share", f"{GTV_SRC[q]};{EILER};{';'.join(OUTSIDE_SRC.values())}",
            f"Метод A: GTV Райдтеха {fmt(a['gtv'])} × доля такси × доля РФ (по заказам: вне РФ {fmt(outs[q]['base'] * 100)}%) / доля Яндекса. "
            "Один метод (A), диапазон — по параметрам; метод B для кварталов не применим (нет квартальных входов)."
            + (" Доля вне РФ 4К25 — между 3К25 и 1К26 (допущение аналитика)." if q == "2025Q4" else "")
            + " Доля заказов и доля GTV вне РФ приняты равными (допущение аналитика)."
            + " Доля вне РФ за 2025 выведена как значение 2026 минус прирост г/г.")
    for q in ("2026Q1", "2026Q2", "2026Q3"):
        row("mkt.turnover", q, "RU", "", "", "", "", "млрд руб.", "", "", "", f"{GTV_SRC.get('2025Q1')};{EILER}",
            "нет данных: доля Яндекса на рынке РФ опубликована только за 2025 г.; перенос ~80% на 2026 г. — гипотеза без источника, "
            "в оценку не включён (market_size.md, «Ограничения»)")
    # доля агрегатора
    row("prt.aggregator_share", "2025", "RU", "aggregator=yandex;basis=turnover", "80", "75", "85", "%", "оценка", "низкая",
        "market_size.aggregator-share", f"{EILER};{MENTODAY}",
        "«~80%» по Eiler (2025); база (заказы или деньги) источником не названа — отнесено к обороту, достоверность низкая. "
        "Диапазон ±5 п.п. — допущение аналитика. Москва >96% заказов (осень 2024, РБК/Mentoday) — не входит в РФ-значение. "
        "Не независимо от mkt.turnover: эта же доля — вход метода A.")
    row("prt.aggregator_share", "2025", "RU", "aggregator=yandex;basis=trips", "", "", "", "%", "", "", "", EILER,
        "нет данных: доля Яндекса по числу поездок по РФ не опубликована; поездки РФ не публикуются (mkt.trips)")
    for agg in ("maxim", "citymobil"):
        row("prt.aggregator_share", "2025", "RU", f"aggregator={agg};basis=turnover", "", "", "", "%", "", "", "", EILER,
            "нет данных: доли других агрегаторов в РФ в открытых источниках не найдены (по Москве: Drivee ~3%, Ситимобил 0,86%, Максим 0,14% осенью 2024 — "
            f"{MENTODAY}, без РФ-значения)")
    return rows


def run(args) -> int:
    root = Path(getattr(args, "root", None) or io.repo_root())
    rows = compute(root)
    io.write_csv(root / OUT, S.INDICATOR_COLUMNS, rows)
    print(f"Записано {len(rows)} строк → {OUT}")
    return 0
