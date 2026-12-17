"""G4: data/reference/aggregators.csv (задача 1d), CONTRACTS.md §8, §12.

run(root) -> (errors, warnings). Только стандартная библиотека.
"""
import csv
import re
from pathlib import Path

COLS = ["aggregator_id", "name_ru", "brand", "entity_type", "legal_name", "inn",
        "ogrn", "parent_group", "website", "source_id", "notes"]
TYPES = {"агрегатор", "служба заказа", "таксопарк", "лизингодатель", "другое"}
W10 = [2, 4, 10, 3, 5, 9, 4, 6, 8]
W11 = [7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
W12 = [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8]


def inn_valid(inn: str) -> bool:
    """Контрольная сумма ИНН (10 цифр — юрлицо, 12 — физлицо/ИП)."""
    if not re.fullmatch(r"\d{10}|\d{12}", inn):
        return False
    d = [int(c) for c in inn]
    def cs(w):
        return sum(a * b for a, b in zip(w, d)) % 11 % 10
    if len(d) == 10:
        return cs(W10) == d[9]
    return cs(W11) == d[10] and cs(W12) == d[11]


def _registry_ids(root: Path) -> set:
    ids = set()
    for p in (root / "sources" / "registry").glob("*.csv"):
        with p.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                ids.add(r.get("source_id", ""))
    return ids


def run(root: Path):
    errors, warnings = [], []
    path = root / "data" / "reference" / "aggregators.csv"
    if not path.is_file():
        return ["[G4] нет data/reference/aggregators.csv"], warnings
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLS:
            errors.append(f"[G4] aggregators.csv: заголовок {reader.fieldnames}, ожидалось {COLS}")
            return errors, warnings
        rows = list(reader)
    reg = _registry_ids(root)
    seen = set()
    for i, r in enumerate(rows, start=2):
        aid = r["aggregator_id"]
        if not re.fullmatch(r"[a-z0-9-]+", aid or ""):
            errors.append(f"[G4] строка {i}: некорректный aggregator_id {aid!r}")
        if aid in seen:
            errors.append(f"[G4] строка {i}: дубль aggregator_id {aid}")
        seen.add(aid)
        if r["entity_type"] not in TYPES:
            errors.append(f"[G4] {aid}: entity_type {r['entity_type']!r} вне перечня")
        inn = r["inn"].strip()
        if inn:
            if not inn_valid(inn):
                errors.append(f"[G4] {aid}: ИНН {inn} — не 10/12 цифр или неверная контрольная сумма")
        elif r["notes"].startswith("нет данных:"):
            warnings.append(f"[G4] {aid}: ИНН не найден (нет данных)")
        else:
            errors.append(f"[G4] {aid}: пустой ИНН без пометки «нет данных:» в notes")
        if r["ogrn"].strip() and not re.fullmatch(r"\d{13}|\d{15}", r["ogrn"].strip()):
            errors.append(f"[G4] {aid}: ОГРН {r['ogrn']} — не 13/15 цифр")
        if not r["source_id"]:
            errors.append(f"[G4] {aid}: пустой source_id")
        elif reg and r["source_id"] not in reg:
            errors.append(f"[G4] {aid}: source_id {r['source_id']} нет в реестре sources/registry/*.csv")
    return errors, warnings


if __name__ == "__main__":
    import sys
    e, w = run(Path(__file__).resolve().parent.parent.parent)
    for m in w:
        print("ПРЕДУПРЕЖДЕНИЕ", m)
    for m in e:
        print("ОШИБКА", m)
    sys.exit(1 if e else 0)
