"""K15: data/published/* совпадает с результатом publish (нет ручных правок); публикация детерминирована."""
import shutil
from pathlib import Path

from pipeline import catalog, publish

ROOT = Path(__file__).resolve().parent.parent


def test_published_matches_publish_output():
    outputs = publish.build_outputs(ROOT, catalog.load_yaml(ROOT))
    for rel, data in outputs.items():
        on_disk = (ROOT / rel).read_bytes()
        assert on_disk == data, f"[K15] {rel} отличается от результата publish — запустите `pipeline publish`"


def test_publish_is_deterministic():
    cat = catalog.load_yaml(ROOT)
    assert publish.build_outputs(ROOT, cat) == publish.build_outputs(ROOT, cat)


def test_publish_twice_does_not_change_files(tmp_path):
    for sub in ("data", "sources", "methodology"):
        shutil.copytree(ROOT / sub, tmp_path / sub, ignore=shutil.ignore_patterns("__pycache__"))
    class A:  # аргументы команды
        root = str(tmp_path)
    assert publish.run(A) == 0
    first = {p: p.read_bytes() for p in (tmp_path / "data" / "published").iterdir()}
    assert publish.run(A) == 0
    assert first == {p: p.read_bytes() for p in (tmp_path / "data" / "published").iterdir()}
    for rel, data in publish.build_outputs(ROOT, catalog.load_yaml(ROOT)).items():
        assert (tmp_path / rel).read_bytes() == data


def test_published_rows_sorted():
    rows = (ROOT / "data/published/indicators.csv").read_text(encoding="utf-8").splitlines()[1:]
    import csv
    keys = [(r[0], r[2], r[1], r[3]) for r in csv.reader(rows)]
    assert keys == sorted(keys)
