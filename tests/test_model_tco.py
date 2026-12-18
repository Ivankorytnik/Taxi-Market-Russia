"""Тесты модели TCO (3b): T1, ручной пересчёт, правило «нет данных», покрытие 10 моделей × 2 позиции."""
import copy
import math
from pathlib import Path

import pytest

from pipeline import io
from pipeline.models import tco

ROOT = Path(__file__).resolve().parent.parent
ITEMS_FLEET = ["fuel_or_energy", "depreciation", "leasing_interest", "insurance", "maintenance", "tires"]


def t(v, lo=None, hi=None):
    return (v, v if lo is None else lo, v if hi is None else hi)


ILLUSTRATIVE = {  # тестовые входы, не данные атласа
    "car_price": t(1_000_000), "residual_pct": t(40), "mileage_km_yr": t(70_000), "term_years": t(3),
    "consumption": t(8), "energy_price": t(70), "leasing_rate_pct": t(20), "advance_pct": t(5),
    "osago_rub_yr": t(8000), "kasko_rub_yr": t(60000), "maintenance_rub_km": t(3), "tires_rub_km": t(0.8),
}


def test_manual_recalc():
    by_item, total = tco.compute_tco(ITEMS_FLEET, ILLUSTRATIVE, "fleet_leasing", "ice")
    assert by_item["fuel"][0] == pytest.approx(5.6)
    assert by_item["depreciation"][0] == pytest.approx(600_000 / 210_000)
    assert by_item["leasing_interest"][0] == pytest.approx(321_038 / 210_000, rel=1e-3)
    assert by_item["insurance"][0] == pytest.approx(68_000 / 70_000)
    assert total[0] == pytest.approx(14.757, abs=0.001)


def test_annuity_interest_matches_schedule():
    f, rate, n = 950_000, 20, 36
    r = rate / 100 / 12
    a = f * r / (1 - (1 + r) ** -n)
    bal, paid = f, 0.0
    for _ in range(n):
        i = bal * r
        paid += i
        bal -= a - i
    assert tco.annuity_interest(f, rate, n) == pytest.approx(paid, rel=1e-9)
    assert bal == pytest.approx(0, abs=1e-6)


def test_bev_uses_energy_item_and_range_is_corners():
    inp = dict(ILLUSTRATIVE, energy_price=(15.0, 5.5, 25.0), consumption=t(18))
    by_item, total = tco.compute_tco(["fuel_or_energy", "depreciation"], inp, "selfemployed", "bev")
    assert "energy" in by_item and "fuel" not in by_item
    assert by_item["energy"] == pytest.approx((18 * 15 / 100, 18 * 5.5 / 100, 18 * 25 / 100))
    assert total[1] <= total[0] <= total[2]


def without_item(dims: str) -> str:
    return ";".join(kv for kv in dims.split(";") if not kv.startswith("cost_item="))


def full_cfg():
    cfg = io.read_yaml(ROOT / "data/models/tco.yml")
    cfg = copy.deepcopy(cfg)
    # тестовая полнота: все недостающие входы заменяются тестовыми значениями (только внутри теста)
    for a in cfg["assumptions"]:
        if a.get("status") == "missing":
            a.pop("status")
            if a["scope"] == "per_model":
                a["per_model"] = {m["model_id"]: {"value": 5.0, "min": 4.0, "max": 6.0, "source_id": ["tco.test"]} for m in cfg["models"]}
            else:
                a.update(value=20.0, min=18.0, max=22.0, source_id=["tco.test"])
    by_id = {a["id"]: a for a in cfg["assumptions"]}
    by_id["car_price"]["per_model"] = {m["model_id"]: {"value": 2e6, "min": 1.9e6, "max": 2.1e6, "source_id": ["tco.test"]} for m in cfg["models"]}
    by_id["osago_rub_yr"]["per_model"] = {m["model_id"]: {"value": 9000, "min": 7000, "max": 11000, "source_id": ["tco.test"]} for m in cfg["models"]}
    by_id["residual_pct"]["per_model"] = {m["model_id"]: {"value": 40, "min": 30, "max": 50, "source_id": ["tco.test"]} for m in cfg["models"]}
    return cfg


def test_T1_sum_of_items_equals_total_on_full_inputs():
    cfg = full_cfg()
    pub = {"car_price": {}, "fuel": {"ai92": {"value": 71.62, "source_id": ["x.a"]}, "ai95": {"value": 77.86, "source_id": ["x.b"]}}}
    rows = tco.build_rows(cfg, pub)
    totals = {r["dims"]: r for r in rows if r["indicator_id"] == "eco.tco_per_km" and r["value"]}
    assert len(totals) == 20
    for dims, tot in totals.items():
        items = [r for r in rows if r["indicator_id"] == "eco.tco_by_item" and without_item(r["dims"]) == dims]
        assert items, dims
        for col in ("value", "value_min", "value_max"):
            s = sum(float(r[col]) for r in items)
            assert math.isclose(s, float(tot[col]), rel_tol=0.005), (dims, col, s, tot[col])
        assert float(tot["value_min"]) <= float(tot["value"]) <= float(tot["value_max"])
        assert tot["kind"] == "оценка" and tot["method_id"] == "tco.per-km"
    # у самозанятого нет процентов по лизингу и КАСКО
    se = [r for r in rows if r["indicator_id"] == "eco.tco_by_item" and "position=selfemployed" in r["dims"]]
    assert not any("leasing_interest" in r["dims"] for r in se)
    assert any("cost_item=leasing_interest" in r["dims"] for r in rows if "position=fleet_leasing" in r["dims"])


def test_missing_input_gives_no_data_row():
    cfg = full_cfg()
    next(a for a in cfg["assumptions"] if a["id"] == "maintenance_rub_km")["per_model"].pop("lada.granta")
    pub = {"car_price": {}, "fuel": {"ai92": {"value": 71, "source_id": ["x.a"]}, "ai95": {"value": 78, "source_id": ["x.b"]}}}
    rows = tco.build_rows(cfg, pub)
    bad = [r for r in rows if r["indicator_id"] == "eco.tco_per_km" and "model=lada.granta" in r["dims"]]
    assert len(bad) == 2 and all(r["value"] == "" and r["notes"].startswith("нет данных:") and "ТО и ремонт" in r["notes"] for r in bad)


def test_real_data_covers_all_pairs_and_never_invents():
    cfg = io.read_yaml(ROOT / "data/models/tco.yml")
    assert len(cfg["models"]) == 10 and set(cfg["positions"]) == {"fleet_leasing", "selfemployed"}
    pub = tco.published_inputs(ROOT)
    rows = tco.build_rows(cfg, pub)
    per_km = [r for r in rows if r["indicator_id"] == "eco.tco_per_km"]
    assert len(per_km) == 20
    for r in per_km:
        assert (r["value"] != "") or r["notes"].startswith("нет данных:")
    # источники у всех параметров с числом
    for a in cfg["assumptions"]:
        if a.get("status") == "missing":
            continue
        entries = [a] if "per_model" not in a else list(a["per_model"].values())
        for e in entries:
            assert e.get("source_id") or "допущение аналитика" in a.get("note", ""), a["id"]


def test_deterministic_output():
    cfg = io.read_yaml(ROOT / "data/models/tco.yml")
    pub = tco.published_inputs(ROOT)
    assert tco.build_rows(cfg, pub) == tco.build_rows(cfg, pub)


def test_tires_optional_total_without_tires_flagged():
    cfg = full_cfg()
    next(a for a in cfg["assumptions"] if a["id"] == "tires_rub_km").update(status="missing")
    pub = {"car_price": {}, "fuel": {"ai92": {"value": 71, "source_id": ["x.a"]}, "ai95": {"value": 78, "source_id": ["x.b"]}}}
    rows = tco.build_rows(cfg, pub)
    tot = [r for r in rows if r["indicator_id"] == "eco.tco_per_km" and r["value"]]
    assert len(tot) == 20 and all("НЕ включает шины" in r["notes"] for r in tot)
    assert not any("cost_item=tires" in r["dims"] for r in rows)
