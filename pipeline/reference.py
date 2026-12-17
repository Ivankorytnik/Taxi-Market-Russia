"""Справочники data/reference/ (§8): загрузка кодов для проверок K4/K5 и проверка столбцов."""
from __future__ import annotations

from pathlib import Path

from pipeline import io, schema as S


class Reference:
    """Коды из справочников; None — справочника ещё нет (проверка по формату с предупреждением)."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.sets: dict[str, set[str] | None] = {}
        self.columns_errors: list[str] = []
        d = self.root / S.REFERENCE_DIR
        for name, key in S.REFERENCE_KEYS.items():
            p = d / name
            if not p.is_file():
                self.sets[name] = None
                continue
            header, rows = io.read_csv(p)
            if header != S.REFERENCE_COLUMNS[name]:
                self.columns_errors.append(
                    f"[REF] data/reference/{name}: столбцы {header} вместо {S.REFERENCE_COLUMNS[name]}")
            self.sets[name] = {r.get(key, "") for r in rows}
            if name == "vehicles.csv":
                self.sets["makes"] = {r.get("make_id", "") for r in rows}

    def codes(self, name: str) -> set[str] | None:
        return self.sets.get(name)

    def geo_known(self, code: str, level: str) -> bool | None:
        """True/False — есть ли код в справочнике; None — справочника нет (проверить нельзя)."""
        if level in ("country", "world"):
            return True
        name = {"fd": "federal_districts.csv", "region": "regions.csv", "city": "cities.csv"}[level]
        s = self.sets.get(name)
        return None if s is None else code in s

    def dim_known(self, key: str, value: str) -> bool | None:
        ref = S.DIMS_REFERENCE.get(key)
        if not ref:
            return True
        name, _col = ref
        s = self.sets.get("makes") if key == "make" else self.sets.get(name)
        return None if s is None else value in s


def check_columns(root: Path) -> list[str]:
    return Reference(root).columns_errors
