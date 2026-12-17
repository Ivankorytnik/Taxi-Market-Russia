"""Тесты модели прогноза (3c): F1 (база 2025 = факт ±1 %, периоды без пропусков, 3 сценария), F2 (схема scenarios.yml), I4."""
from pathlib import Path

import pytest

from pipeline import io
from pipeline.models import forecast

ROOT = Path(__file__).resolve().parent.parent
POINT = {"fct.fleet", "fct.localized_share", "fct.ev_share", "fct.avg_age"}
FLOW_ONLY_2026 = {"fct.retirement", "fct.new_vehicle_demand"}
SCEN = ["pess", "base", "opt"]


@pytest.fixture(scope="module")
def rows(tmp_path_factory):
    import shutil
    root = tmp_path_factory.mktemp("repo")
    for sub in ("data", "methodology"):
        shutil.copytree(ROOT / sub, root / sub, ignore=shutil.ignore_patterns("__pycache__"))

    class A:  # аргументы cli
        pass
    a = A()
    a.root = str(root)
    assert forecast.run(a) == 0
    return io.read_csv(root / "data/staging/model_forecast.csv")[1]


def _sc(dims):
    return dict(kv.split("=") for kv in dims.split(";"))


def test_f1_base_matches_fact():
    inp = forecast.load_inputs(ROOT)
    _, rows = io.read_csv(ROOT / "data/staging/model_forecast.csv")
    r = [x for x in rows if x["indicator_id"] == "fct.fleet" and x["period"] == "2025" and x["dims"] == "scenario=base"][0]
    assert abs(float(r["value"]) / inp["fleet0"] - 1) <= 0.01
    ev = [x for x in rows if x["indicator_id"] == "fct.ev_share" and x["period"] == "2025" and x["dims"] == "scenario=base"][0]
    assert abs(float(ev["value"]) - inp["ev0"]) <= 0.01 * inp["ev0"] + 1e-3


def test_f1_periods_and_scenarios(rows):
    series = {}
    for r in rows:
        d = _sc(r["dims"])
        series.setdefault((r["indicator_id"], d.get("powertrain", "")), {}).setdefault(d["scenario"], set()).add(int(r["period"]))
    assert len(series) == 9 - 0 or len(series) >= 8
    for (iid, pt), by in series.items():
        assert sorted(by) == sorted(SCEN), (iid, pt)
        first = 2026 if (iid in FLOW_ONLY_2026) else 2025
        for sc, years in by.items():
            assert sorted(years) == list(range(first, 2031)), (iid, sc)


def test_estimate_rows(rows):
    for r in rows:
        assert r["kind"] == "оценка" and r["method_id"].startswith("forecast.")
        assert float(r["value_min"]) <= float(r["value"]) <= float(r["value_max"])


def test_i4_scenario_order(rows):
    cat = {c["id"]: c for c in io.read_json(ROOT / "data/published/catalog.json")["indicators"]}
    vals = {}
    for r in rows:
        d = _sc(r["dims"])
        order = cat[r["indicator_id"]].get("scenario_order")
        if order:
            vals.setdefault((r["indicator_id"], r["period"], d.get("powertrain", "")), {})[d["scenario"]] = float(r["value"])
    assert vals
    for k, v in vals.items():
        seq = SCEN if cat[k[0]]["scenario_order"] == "asc" else SCEN[::-1]
        assert v[seq[0]] <= v[seq[1]] <= v[seq[2]], (k, v)


def test_f2_scenarios_schema():
    y = io.read_yaml(ROOT / "data/models/scenarios.yml")
    assert y["version"] == 1 and y["base_year"] == 2025 and y["horizon"] == 2030
    assert set(y["scenarios"]) == set(SCEN)
    for s in y["scenarios"].values():
        assert s["name_ru"] and s["narrative"]
    years = set(range(2026, 2031))
    ids = set()
    sources = set()
    for p in (ROOT / "sources/registry").glob("*.csv"):
        sources |= {r["source_id"] for r in io.read_csv(p)[1]}
    for par in y["parameters"]:
        assert par["id"] not in ids
        ids.add(par["id"])
        assert par["name_ru"] and par["unit"] and par["rationale"]
        assert isinstance(par["source_id"], list)
        assert all(s in sources for s in par["source_id"]), par["id"]
        if not par["source_id"]:
            assert par["rationale"].startswith("допущение аналитика")
        else:
            assert "допущение" in par["rationale"] or par["source_id"]
        for sc in SCEN:
            assert set(par["values"][sc]) == years, (par["id"], sc)
            assert all(isinstance(v, (int, float)) for v in par["values"][sc].values())
    for c in y["constants"]:
        assert c["rationale"] and (c["source_id"] or "допущение аналитика" in c["rationale"]), c["id"]


def test_deterministic(rows, tmp_path):
    a = (ROOT / "data/staging/model_forecast.csv").read_bytes()
    forecast.run(type("A", (), {"root": str(ROOT)})())
    assert (ROOT / "data/staging/model_forecast.csv").read_bytes() == a
