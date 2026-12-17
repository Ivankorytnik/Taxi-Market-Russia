"""CT1: catalog.json соответствует indicators.yml; уникальные id, поля и enum'ы по §5."""
import json
from pathlib import Path

from pipeline import catalog, schema as S

ROOT = Path(__file__).resolve().parent.parent


def test_catalog_json_equals_yaml():
    yml = catalog.load_yaml(ROOT)
    js = json.loads((ROOT / S.CATALOG_JSON).read_text(encoding="utf-8"))
    assert js == yml, "[CT1] catalog.json не соответствует indicators.yml — запустите publish"


def test_catalog_structure():
    errors = catalog.check_catalog(catalog.load_yaml(ROOT))
    assert errors == []


def test_catalog_counts():
    cat = catalog.load_yaml(ROOT)
    ids = [i["id"] for i in cat["indicators"]]
    assert len(ids) == len(set(ids)) == 97
    per_block = {b: sum(1 for i in cat["indicators"] if i["block"] == b) for b in S.BLOCKS}
    assert per_block == {"mkt": 18, "prt": 11, "flt": 16, "ren": 15, "eco": 19, "ele": 5, "reg": 5, "fct": 8}


def test_catalog_detects_broken_entry():
    cat = catalog.load_yaml(ROOT)
    cat["indicators"][1]["id"] = cat["indicators"][0]["id"]
    cat["indicators"][2]["allowed_kinds"] = ["вымысел"]
    errors = catalog.check_catalog(cat)
    assert any("повтор id" in e for e in errors)
    assert any("allowed_kinds" in e for e in errors)
