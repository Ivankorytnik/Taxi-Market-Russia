"""Юнит-тесты validate: испорченная строка ловится соответствующей проверкой."""
import shutil
from datetime import date
from pathlib import Path

import pytest

from pipeline import catalog, io, schema as S, validate

ROOT = Path(__file__).resolve().parent.parent
TODAY = date.today()  # as_of не позже сегодняшней даты; фиксированная дата ломалась на новых данных


@pytest.fixture()
def repo(tmp_path):
    for sub in ("data", "sources", "methodology"):
        shutil.copytree(ROOT / sub, tmp_path / sub, ignore=shutil.ignore_patterns("__pycache__"))
    # Детерминированный набор: только замороженные строки R0 (tests/fixtures), без данных задач Ф2/Ф3,
    # чтобы тесты не зависели от того, в какой staging-файл задачи перенесли строки.
    for f in (tmp_path / "data/staging").glob("*.csv"):
        if f.name != "regulations.csv":
            f.unlink()
    shutil.copy(ROOT / "tests/fixtures/staging_r0.csv", tmp_path / "data/staging/r0.csv")
    return tmp_path


def mutate(repo: Path, **changes):
    """Меняет поля первой строки staging/r0.csv (или строки, найденной по indicator_id)."""
    path = repo / "data/staging/r0.csv"
    header, rows = io.read_csv(path)
    target = changes.pop("_row", 0)
    rows[target].update(changes)
    io.write_csv(path, header, rows)


def codes(repo: Path) -> set[str]:
    errors, _ = validate.run_all(repo, catalog.load_yaml(repo), today=TODAY)
    return {e[1:e.index("]")] for e in errors}


def test_clean_repo_has_no_errors(repo):
    errors, _ = validate.run_all(repo, catalog.load_yaml(repo), today=TODAY)
    assert errors == []


@pytest.mark.parametrize("change, code", [
    ({"indicator_id": "prt.no_such"}, "K2"),
    ({"period": "2025Q1"}, "K3"),                      # quarter для point запрещён
    ({"period": "2025-13"}, "K3"),
    ({"geo_code": "RU-MOW.moskva-x y"}, "K4"),
    ({"geo_code": "FD-URA"}, "K4"),                    # уровень fd не разрешён показателю
    ({"dims": "powertrain=bev"}, "K5"),                # ключ не разрешён показателю
    ({"unit": "тыс. записей"}, "K6"),
    ({"kind": "оценка"}, "K7"),                        # оценка не разрешена для prt.carriers_records
    ({"confidence": "отличная"}, "K7"),
    ({"source_id": "r0.net-takogo"}, "K8"),
    ({"value": "0"}, "K12"),
    ({"value": "", "notes": "пусто"}, "K13"),
    ({"as_of": "2999-01-01"}, "K14"),
    ({"as_of": "17.12.2026"}, "K14"),
    ({"source_page": ""}, "K14"),                      # факт без source_page
    ({"value": "-5"}, "K11"),                          # ниже bounds
    ({"value": "abc"}, "K11"),
])
def test_corrupted_row_is_caught(repo, change, code):
    mutate(repo, **change)
    assert code in codes(repo)


def test_estimate_checks(repo):
    header, rows = io.read_csv(repo / "data/staging/r0.csv")
    i = next(n for n, r in enumerate(rows) if r["kind"] == "оценка")
    mutate(repo, _row=i, value_max="1")  # max < value
    assert {"K10", "K11"} & codes(repo)
    mutate(repo, _row=i, value_max=rows[i]["value"], method_id="")
    assert "K10" in codes(repo) or "K14" in codes(repo)


def test_min_equals_max_requires_one_method(repo):
    header, rows = io.read_csv(repo / "data/staging/r0.csv")
    i = next(n for n, r in enumerate(rows) if r["kind"] == "оценка")
    mutate(repo, _row=i, notes="без пометки")
    assert "K10" in codes(repo)


def test_duplicate_key_k9(repo):
    path = repo / "data/staging/r0.csv"
    header, rows = io.read_csv(path)
    io.write_csv(path, header, rows + [dict(rows[0])])
    assert "K9" in codes(repo)


def test_header_k1(repo):
    path = repo / "data/staging/r0.csv"
    header, rows = io.read_csv(path)
    io.write_csv(path, header[1:] + header[:1], rows)
    assert "K1" in codes(repo)


def test_unknown_method_m1(repo):
    header, rows = io.read_csv(repo / "data/staging/r0.csv")
    i = next(n for n, r in enumerate(rows) if r["kind"] == "оценка")
    mutate(repo, _row=i, method_id="calc.no-such-method")
    assert "M1" in codes(repo)


def test_registry_checks(repo):
    path = repo / "sources/registry/r0.csv"
    header, rows = io.read_csv(path)
    rows[0]["url"] = "ftp://bad"
    rows[1]["source_id"] = "xx.wrong-prefix"
    rows[2]["access"] = "как-то"
    io.write_csv(path, header, rows)
    errors, _ = validate.run_all(repo, catalog.load_yaml(repo), today=TODAY)
    assert sum(e.startswith("[R1]") for e in errors) >= 3


def test_duplicate_url_is_warning_r2(repo):
    path = repo / "sources/registry/zzz.csv"
    header, rows = io.read_csv(repo / "sources/registry/r0.csv")
    rows = [dict(rows[0], source_id="zzz.duplicate")]
    io.write_csv(path, header, rows)
    errors, warnings = validate.run_all(repo, catalog.load_yaml(repo), today=TODAY)
    assert not errors
    assert any(w.startswith("[R2]") for w in warnings)


def test_raw_snapshot_r3(repo):
    raw = repo / "sources/raw/r0.mintrans-itogi-2025"
    raw.mkdir(parents=True)
    (raw / "doc.txt").write_text("текст", encoding="utf-8")
    path = repo / "sources/registry/r0.csv"
    header, rows = io.read_csv(path)
    rows[0].update(raw_path="sources/raw/r0.mintrans-itogi-2025/doc.txt", sha256="0" * 64)
    io.write_csv(path, header, rows)
    errors, _ = validate.run_all(repo, catalog.load_yaml(repo), today=TODAY)
    assert any(e.startswith("[R3]") for e in errors)


def _row(repo, **kw):
    base = dict(indicator_id="flt.vehicle_records", period="2025", geo_code="RU", dims="", value="100", value_min="",
                value_max="", unit="записей", kind="факт", confidence="средняя", method_id="",
                source_id="r0.mintrans-itogi-2025", source_page="с. 1", as_of="2026-12-17", notes="")
    base.update(kw)
    return base


def test_invariants_i1_i2_i3(repo):
    cat = catalog.by_id(catalog.load_yaml(repo))
    rows = [("t.csv", n, r) for n, r in enumerate([
        _row(repo, indicator_id="flt.vehicle_records", value="100"),
        _row(repo, indicator_id="flt.permits_active", unit="разрешений", value="150"),    # I1: больше записей
        _row(repo, indicator_id="flt.vehicle_records", geo_code="RU-SVE", value="70"),
        _row(repo, indicator_id="flt.vehicle_records", geo_code="RU-MOW", value="50"),     # I2: 120 > 100
        _row(repo, indicator_id="flt.vehicle_records", period="2026", value="300"),        # I3: ×3
    ], start=2)]
    errors, warnings = validate.check_invariants(rows, cat)
    assert any(e.startswith("[I1]") for e in errors)
    assert any(e.startswith("[I2]") for e in errors)
    assert any(w.startswith("[I3]") for w in warnings)


def test_invariant_i4_scenario_order(repo):
    cat = catalog.by_id(catalog.load_yaml(repo))
    mk = lambda sc, v: ("t.csv", 2, _row(repo, indicator_id="fct.fleet", period="2027", dims=f"scenario={sc}", value=v))
    errors, _ = validate.check_invariants([mk("pess", "10"), mk("base", "9"), mk("opt", "12")], cat)
    assert any(e.startswith("[I4]") for e in errors)
    errors, _ = validate.check_invariants([mk("pess", "8"), mk("base", "9"), mk("opt", "12")], cat)
    assert errors == []


def test_snapshot_manifest_sn1(repo):
    snap = repo / "snapshots/2026Q3"
    snap.mkdir(parents=True)
    (snap / "a.txt").write_text("a", encoding="utf-8")
    import json
    from pipeline.registry import sha256_file
    (snap / "MANIFEST.json").write_text(json.dumps({"files": [{"path": "a.txt", "sha256": sha256_file(snap / "a.txt")}]}))
    assert validate.check_snapshots(repo) == []
    (snap / "a.txt").write_text("изменено", encoding="utf-8")
    assert any(e.startswith("[SN1]") for e in validate.check_snapshots(repo))


def test_period_rules():
    assert S.period_kind("2026-01..2026-09") == "range"
    assert S.period_kind("2026-09..2026-01") is None
    assert S.period_kind("2025-02-30") is None
    assert S.period_allowed("point", ["year", "date"], "month")
    assert not S.period_allowed("point", ["year", "date"], "quarter")
    assert not S.period_allowed("interval", ["year", "quarter"], "date")
    assert S.quarter_bucket("2025") == "2025Q4" and S.quarter_bucket("2026-08") == "2026Q3"


def test_cli_missing_module_message(capsys, monkeypatch):
    from pipeline import cli
    monkeypatch.setitem(cli.COMMANDS, "build", "pipeline._not_implemented_for_test")
    assert cli.main(["build", "--period", "2026Q3", "--out", "x.html"]) == 2
    assert "ещё не реализован" in capsys.readouterr().err


def test_snapshot_and_coverage(repo, tmp_path):
    from pipeline import coverage, snapshot

    class A:
        root = str(repo)
        period = "2026Q3"
    assert snapshot.run(A) == 0
    assert (repo / "snapshots/2026Q3/MANIFEST.json").is_file()
    assert validate.check_snapshots(repo) == []
    assert snapshot.run(A) == 1  # повторно — отказ

    class C:
        root = str(repo)
        period = "2026Q3"
        out = "research/coverage_2026Q3.md"
    assert coverage.run(C) == 0
    text = (repo / "research/coverage_2026Q3.md").read_text(encoding="utf-8")
    assert "prt.carriers_records" in text and "есть" in text
