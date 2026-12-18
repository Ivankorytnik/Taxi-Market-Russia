"""Модель TCO (задача 3b): `uv run python -m pipeline model tco` → data/staging/model_tco.csv.

Методика — methodology/tco.md (method_id tco.per-km). Входы: data/published/indicators.csv + data/models/tco.yml.
Правило проекта (AGENTS.md Д5, Д9): статья без источника не заменяется «типичным» значением; если не хватает
хотя бы одной обязательной статьи, TCO модели/позиции = строка «нет данных:» с перечнем недостающего.
Модель детерминирована: повторный запуск даёт тот же файл.
"""
from __future__ import annotations

import itertools
from pathlib import Path

from pipeline import io, schema as S

METHOD_ID = "tco.per-km"
OUT_NAME = "model_tco.csv"

Triple = tuple[float, float, float]  # (value, min, max)

NAMES = {
    "car_price": "цена нового автомобиля",
    "residual_pct": "остаточная стоимость",
    "mileage_km_yr": "годовой пробег",
    "term_years": "срок использования",
    "consumption": "расход топлива/энергии",
    "energy_price": "цена топлива/энергии",
    "leasing_rate_pct": "ставка лизинга",
    "advance_pct": "аванс по лизингу",
    "osago_rub_yr": "ОСАГО для такси",
    "kasko_rub_yr": "КАСКО для такси",
    "maintenance_rub_km": "ТО и ремонт на 1 км",
    "tires_rub_km": "шины на 1 км",
}


# ───────────────────────── формулы статей (руб./км) ─────────────────────────
def annuity_interest(financed: float, rate_pct: float, months: int) -> float:
    """Сумма процентов по аннуитету: A·n − F, A = F·r/(1 − (1+r)^−n), r = ставка/12."""
    r = rate_pct / 100 / 12
    if months <= 0 or financed <= 0:
        return 0.0
    if r == 0:
        return 0.0
    a = financed * r / (1 - (1 + r) ** -months)
    return a * months - financed


def item_fuel_or_energy(p: dict) -> float:
    return p["consumption"] * p["energy_price"] / 100


def item_depreciation(p: dict) -> float:
    return p["car_price"] * (1 - p["residual_pct"] / 100) / (p["term_years"] * p["mileage_km_yr"])


def item_leasing_interest(p: dict) -> float:
    financed = p["car_price"] * (1 - p["advance_pct"] / 100)
    interest = annuity_interest(financed, p["leasing_rate_pct"], round(p["term_years"] * 12))
    return interest / (p["term_years"] * p["mileage_km_yr"])


def item_insurance(p: dict) -> float:
    return (p["osago_rub_yr"] + p.get("kasko_rub_yr", 0.0)) / p["mileage_km_yr"]


def item_maintenance(p: dict) -> float:
    return p["maintenance_rub_km"]


def item_tires(p: dict) -> float:
    return p["tires_rub_km"]


# статья → (cost_item для powertrain, функция, входы)
ITEM_FUNCS = {
    "fuel_or_energy": (item_fuel_or_energy, ["consumption", "energy_price"]),
    "depreciation": (item_depreciation, ["car_price", "residual_pct", "term_years", "mileage_km_yr"]),
    "leasing_interest": (item_leasing_interest, ["car_price", "advance_pct", "leasing_rate_pct", "term_years", "mileage_km_yr"]),
    "insurance": (item_insurance, ["osago_rub_yr", "kasko_rub_yr", "mileage_km_yr"]),
    "maintenance": (item_maintenance, ["maintenance_rub_km"]),
    "tires": (item_tires, ["tires_rub_km"]),
}


def cost_item_name(item: str, powertrain: str) -> str:
    if item == "fuel_or_energy":
        return "energy" if powertrain == "bev" else "fuel"
    return item


def eval_item(item: str, inputs: dict[str, Triple], position: str) -> Triple:
    """Значение статьи и диапазон: перебор углов (min/max) входов статьи; value — по value входов."""
    func, names = ITEM_FUNCS[item]
    names = [n for n in names if n in inputs]
    nominal = {n: inputs[n][0] for n in names}
    vals = [func(nominal)]
    for combo in itertools.product(*[(inputs[n][1], inputs[n][2]) for n in names]):
        vals.append(func(dict(zip(names, combo))))
    return func(nominal), min(vals), max(vals)


def compute_tco(position_items: list[str], inputs: dict[str, Triple], position: str, powertrain: str):
    """Возвращает {cost_item: (v, lo, hi)} и итог (v, lo, hi); итог = сумма статей (T1 выполняется по построению)."""
    by_item: dict[str, Triple] = {}
    for item in position_items:
        if item == "tires" and "tires_rub_km" not in inputs:
            continue  # необязательная статья без источника: не подставляется, не равна нулю (см. notes строк)
        by_item[cost_item_name(item, powertrain)] = eval_item(item, inputs, position)
    total = tuple(sum(t[i] for t in by_item.values()) for i in range(3))
    return by_item, total


# ───────────────────────── входы ─────────────────────────
def parse_dims(s: str) -> dict[str, str]:
    return dict(kv.split("=", 1) for kv in s.split(";") if kv)


def published_inputs(root: Path) -> dict:
    """car_price по моделям и цены бензина АИ-92/АИ-95 из data/published/indicators.csv (последний непустой период)."""
    path = Path(root) / S.PUBLISHED_DIR / "indicators.csv"
    out = {"car_price": {}, "fuel": {}}
    if not path.is_file():
        return out
    _, rows = io.read_csv(path)
    best: dict = {}
    for r in rows:
        if r["indicator_id"] not in ("eco.car_price", "eco.fuel_price") or r["value"] == "":
            continue
        d = parse_dims(r["dims"])
        key = (r["indicator_id"], d.get("model") or d.get("fuel"))
        if key not in best or r["period"] > best[key][0]:
            best[key] = (r["period"], float(r["value"]), r["source_id"])
    for (ind, k), (period, v, sid) in best.items():
        if ind == "eco.car_price":
            out["car_price"][k] = {"value": v, "period": period, "source_id": sid.split(";")}
        else:
            out["fuel"][k] = {"value": v, "period": period, "source_id": sid.split(";")}
    return out


def triple(d: dict) -> Triple | None:
    if d.get("value") is None and d.get("min") is None:
        return None
    lo = d.get("min", d.get("value"))
    hi = d.get("max", d.get("value"))
    v = d.get("value", (lo + hi) / 2)
    return float(v), float(lo), float(hi)


def resolve_inputs(cfg: dict, pub: dict, model: dict, position: str) -> tuple[dict[str, Triple], dict[str, list[str]], list[str]]:
    """Входы модели × позиции: значения, источники по входам, список отсутствующих обязательных входов."""
    mid, pt = model["model_id"], model["powertrain"]
    required = cfg["positions"][position]["required"] + cfg["positions"][position].get("optional", [])
    optional = set(cfg["positions"][position].get("optional", []))
    by_id = {a["id"]: a for a in cfg["assumptions"]}
    vals: dict[str, Triple] = {}
    srcs: dict[str, list[str]] = {}
    missing: list[str] = []

    def put(name, tr, sources):
        if tr is None:
            return False
        vals[name], srcs[name] = tr, sorted(set(sources))
        return True

    for name in required:
        ok = False
        if name == "car_price":
            p = pub["car_price"].get(mid)
            if p:
                ok = put(name, (p["value"], p["value"], p["value"]), p["source_id"])
            else:
                a = by_id.get("car_price", {}).get("per_model", {}).get(mid)
                ok = bool(a) and put(name, triple(a), a["source_id"])
        elif name == "energy_price":
            if pt == "bev":
                a = by_id.get("energy_price_rub_kwh", {})
                ok = put(name, triple(a), a.get("source_id", [])) if a.get("value") is not None else False
            else:
                lo, hi = pub["fuel"].get("ai92"), pub["fuel"].get("ai95")
                if lo and hi:
                    ok = put(name, ((lo["value"] + hi["value"]) / 2, lo["value"], hi["value"]), lo["source_id"] + hi["source_id"])
        else:
            a = by_id.get(name)
            if a and a.get("status") != "missing":
                if a.get("scope") == "per_model":
                    pm = a.get("per_model", {}).get(mid)
                    ok = bool(pm) and put(name, triple(pm), pm["source_id"])
                else:
                    ok = put(name, triple(a), a.get("source_id", []))
        if not ok and name not in optional:
            missing.append(name)
    return vals, srcs, missing


# ───────────────────────── строки результата ─────────────────────────
def fmt(x: float) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".") if abs(x) < 1000 else f"{x:.2f}".rstrip("0").rstrip(".")


def build_rows(cfg: dict, pub: dict, root: Path | None = None) -> list[dict]:
    period, as_of = cfg["period"], cfg["as_of"]
    rows: list[dict] = []

    def base(ind, dims, unit, period_=None):
        return {"indicator_id": ind, "period": period_ or period, "geo_code": cfg.get("geo", "RU"),
                "dims": ";".join(f"{k}={dims[k]}" for k in sorted(dims)), "value": "", "value_min": "", "value_max": "",
                "unit": unit, "kind": "", "confidence": "", "method_id": "", "source_id": "", "source_page": "",
                "as_of": as_of, "notes": ""}

    for model in cfg["models"]:
        for position in cfg["positions"]:
            vals, srcs, missing = resolve_inputs(cfg, pub, model, position)
            dims = {"model": model["model_id"], "position": position, "powertrain": model["powertrain"]}
            found_src = sorted({s for v in srcs.values() for s in v})
            if missing:
                r = base("eco.tco_per_km", dims, "руб./км")
                r["source_id"] = ";".join(found_src)
                r["notes"] = ("нет данных: TCO не посчитан, нет источников для статей/входов: "
                              + "; ".join(NAMES[m] for m in missing)
                              + ". Найдено: " + (", ".join(NAMES[k] for k in vals) or "ничего") + ". Методика — methodology/tco.md.")
                rows.append(r)
                continue
            items = cfg["positions"][position]["items"]
            by_item, total = compute_tco(items, vals, position, model["powertrain"])
            all_src = ";".join(sorted({s for v in srcs.values() for s in v}))
            partial = ("; НЕ включает шины: ресурс шин в такси в источниках не найден (нижняя оценка по этой статье)"
                       if "tires_rub_km" not in vals else "")
            for ci, t in sorted(by_item.items()):
                r = base("eco.tco_by_item", dict(dims, cost_item=ci), "руб./км")
                r.update(value=fmt(t[0]), value_min=fmt(t[1]), value_max=fmt(t[2]), kind="оценка", confidence="низкая",
                         method_id=METHOD_ID, source_id=all_src, notes="оценка по методу tco.per-km; диапазон — перебор min/max входов статьи" + partial)
                rows.append(r)
            r = base("eco.tco_per_km", dims, "руб./км")
            r.update(value=fmt(total[0]), value_min=fmt(total[1]), value_max=fmt(total[2]), kind="оценка", confidence="низкая",
                     method_id=METHOD_ID, source_id=all_src, notes="сумма статей eco.tco_by_item; налоги и комиссии агрегатора не входят" + partial)
            rows.append(r)
            mil = vals["mileage_km_yr"]
            r = base("eco.tco_monthly", dims, "руб./мес.")
            r.update(value=fmt(total[0] * mil[0] / 12), value_min=fmt(total[1] * mil[1] / 12), value_max=fmt(total[2] * mil[2] / 12),
                     kind="оценка", confidence="низкая", method_id=METHOD_ID, source_id=all_src,
                     notes="TCO на км × годовой пробег / 12; границы — min×min и max×max" + partial)
            rows.append(r)

    # eco.residual_value: остаточная стоимость такси из tco.yml; без входа — явная строка «нет данных»
    by_id = {a["id"]: a for a in cfg["assumptions"]}
    res = by_id.get("residual_pct", {})
    for model in cfg["models"]:
        r = base("eco.residual_value", {"age_band": "3-5", "model": model["model_id"]}, "% цены нового")
        pm = res.get("per_model", {}).get(model["model_id"]) if res.get("status") != "missing" else None
        tr = triple(pm) if pm else None
        if tr:
            r.update(value=fmt(tr[0]), value_min=fmt(tr[1]), value_max=fmt(tr[2]), kind="оценка", confidence="низкая",
                     method_id=METHOD_ID, source_id=";".join(sorted(set(pm["source_id"]))),
                     notes="оценка: остаточная стоимость трёхлетней машины на вторичке × (1 − дисконт бывшего такси 30–40 %); " + pm.get("note", ""))
        else:
            r["notes"] = "нет данных: остаточная стоимость автомобилей такси после 3–4 лет не найдена в источниках."
        rows.append(r)
    for position in cfg["positions"]:
        r = base("eco.driver_income", {"position": position}, "руб./мес.", period_="2026")
        r["source_id"] = "tco.finuslugi-taxi-income-2026-04-10"
        r["notes"] = ("нет данных: доход по позиции не считается — нет выручки на км/смену по источникам; "
                      "найдено только: чистый доход 45–65 тыс. руб./мес. при 8-часовой смене (Финуслуги, 2026-04-10, "
                      "позиция не указана), комиссия 22–25 % + парк 3–5 %, НПД 4/6 %.")
        rows.append(r)
    return rows


def run(args=None) -> int:
    root = Path(getattr(args, "root", None) or io.repo_root())
    cfg = io.read_yaml(root / "data/models/tco.yml")
    pub = published_inputs(root)
    if not (root / S.PUBLISHED_DIR / "indicators.csv").is_file():
        print("Предупреждение: нет data/published/indicators.csv — цены и топливо не прочитаны; сначала `pipeline publish`.")
    rows = build_rows(cfg, pub)
    rows.sort(key=lambda r: (r["indicator_id"], r["dims"], r["period"]))
    io.write_csv(root / S.STAGING_DIR / OUT_NAME, S.INDICATOR_COLUMNS, rows)
    n_ok = sum(1 for r in rows if r["indicator_id"] == "eco.tco_per_km" and r["value"] != "")
    n_all = sum(1 for r in rows if r["indicator_id"] == "eco.tco_per_km")
    print(f"model tco: {n_all} пар модель×позиция, TCO посчитан для {n_ok}; строк {len(rows)} → {S.STAGING_DIR}/{OUT_NAME}")
    return 0
