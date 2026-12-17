"""CT2: datapackage.json валиден (frictionless) и совпадает со столбцами §2, §6, §7, §8."""
import json
from pathlib import Path

import pytest

from pipeline import schema as S

ROOT = Path(__file__).resolve().parent.parent
DP = ROOT / S.DATAPACKAGE
EXPECTED = {
    "indicators": S.INDICATOR_COLUMNS,
    "regulations": S.REGULATION_COLUMNS,
    "sources": S.SOURCE_COLUMNS,
    "federal_districts": S.REFERENCE_COLUMNS["federal_districts.csv"],
    "regions": S.REFERENCE_COLUMNS["regions.csv"],
    "cities": S.REFERENCE_COLUMNS["cities.csv"],
    "vehicles": S.REFERENCE_COLUMNS["vehicles.csv"],
    "aggregators": S.REFERENCE_COLUMNS["aggregators.csv"],
}


def test_descriptor_valid_frictionless():
    from frictionless import Package
    desc = json.loads(DP.read_text(encoding="utf-8"))
    report = Package.validate_descriptor(desc)
    assert report.valid, report.flatten(["type", "message"])
    assert {r.name for r in Package.from_descriptor(desc).resources} == set(EXPECTED)


def test_fields_match_schema():
    d = json.loads(DP.read_text(encoding="utf-8"))
    for res in d["resources"]:
        assert [f["name"] for f in res["schema"]["fields"]] == EXPECTED[res["name"]], res["name"]


@pytest.mark.parametrize("name", ["indicators", "regulations", "sources"])
def test_published_data_valid_frictionless(name):
    """Данные published/* проходят проверку frictionless по схеме из datapackage.json."""
    from frictionless import Resource
    d = json.loads(DP.read_text(encoding="utf-8"))
    desc = next(r for r in d["resources"] if r["name"] == name)
    res = Resource.from_descriptor(desc, basepath=str(DP.parent))
    report = res.validate()
    assert report.valid, report.flatten(["rowNumber", "fieldName", "type", "message"])[:5]
