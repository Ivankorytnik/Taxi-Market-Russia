"""MS1 и юнит-тесты модели объёма рынка (задача 3a)."""
import csv
import re
from pathlib import Path

import pytest

from pipeline import io
from pipeline.models import market

ROOT = Path(__file__).resolve().parent.parent
EXTERNAL = {"obshchestvennyi-sovet-taksi": 1092.0, "businesstat": 1590.0}


def rows():
    return list(csv.DictReader((ROOT / "data/staging/model_market.csv").open(encoding="utf-8")))


def turnover_2025():
    return next(r for r in rows() if r["indicator_id"] == "mkt.turnover" and r["period"] == "2025")


def test_ms1_range_covers_external_or_section_present():
    r = turnover_2025()
    lo, hi = float(r["value_min"]), float(r["value_max"])
    covered = all(lo <= v <= hi for v in EXTERNAL.values())
    text = (ROOT / "methodology/market_size.md").read_text(encoding="utf-8")
    assert covered or "## Расхождение с внешними оценками" in text


def test_min_value_max_and_kind():
    r = turnover_2025()
    assert float(r["value_min"]) <= float(r["value"]) <= float(r["value_max"])
    assert r["kind"] == "оценка" and r["method_id"] == "market_size.synthesis"


def test_quarters_sum_to_year():
    rs = [x for x in rows() if x["indicator_id"] == "mkt.turnover" and re.fullmatch(r"2025Q\d", x["period"])]
    assert len(rs) == 4
    assert sum(float(x["value"]) for x in rs) == pytest.approx(float(turnover_2025()["value"]), abs=0.3)


def test_methods_documented_and_at_least_two():
    text = (ROOT / "methodology/market_size.md").read_text(encoding="utf-8")
    for m in ("gtv-yandex-share", "fleet-output-check", "synthesis", "aggregator-share"):
        assert f"method_id: market_size.{m}" in text


def test_model_is_deterministic_and_matches_file():
    a = io.csv_bytes(market.S.INDICATOR_COLUMNS, market.compute(ROOT))
    assert a == io.csv_bytes(market.S.INDICATOR_COLUMNS, market.compute(ROOT))
    assert a == (ROOT / "data/staging/model_market.csv").read_bytes()


def test_russia_gtv_share():
    assert market.russia_gtv_share({"x": 0.4}, 1.0)["x"] == pytest.approx(0.6)
    assert market.russia_gtv_share({"x": 0.4}, 0.7)["x"] > 0.6


def test_method_a_formula():
    inp = {("mkt.yandex_ridetech_gtv", "2025Q1", "WORLD", ""): {"value": "100"}}
    outs = {"2025Q1": {"base": 0.4, "min": 0.4, "max": 0.4}}
    a = market.method_a_quarter(inp, "2025Q1", outs)
    assert a["base"] == pytest.approx(100 * 0.95 * 0.6 / 0.8)
    assert a["min"] < a["base"] < a["max"]


def test_no_data_rows_have_no_value():
    for r in rows():
        if r["value"] == "":
            assert r["notes"].startswith("нет данных:") and r["kind"] == ""
