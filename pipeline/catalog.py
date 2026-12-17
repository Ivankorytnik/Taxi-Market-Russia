"""Каталог показателей: загрузка indicators.yml / catalog.json и проверка структуры (§5, CT1)."""
from __future__ import annotations

from pathlib import Path

from pipeline import io, schema as S


def load_yaml(root: Path) -> dict:
    return io.read_yaml(Path(root) / S.CATALOG_YAML)


def load_json(root: Path) -> dict:
    return io.read_json(Path(root) / S.CATALOG_JSON)


def by_id(catalog: dict) -> dict[str, dict]:
    return {i["id"]: i for i in catalog["indicators"]}


def to_json_bytes(catalog: dict) -> bytes:
    return io.json_bytes(catalog)


def check_catalog(catalog: dict) -> list[str]:
    """Структура каталога: уникальные id, обязательные поля и enum'ы (§5)."""
    errors: list[str] = []
    blocks = catalog.get("blocks") or {}
    seen: set[str] = set()
    for n, ind in enumerate(catalog.get("indicators") or [], start=1):
        iid = ind.get("id", f"#{n}")
        where = f"[CT1] каталог {iid}"
        if iid in seen:
            errors.append(f"{where}: повтор id")
        seen.add(iid)
        if not schema_id_ok(iid):
            errors.append(f"{where}: id не по шаблону <блок>.<имя_snake_case>")
        for f in schema_fields(ind):
            if f not in ind:
                errors.append(f"{where}: нет поля {f}")
        extra = set(ind) - set(S.CATALOG_FIELDS) - {"scenario_order"}
        if extra:
            errors.append(f"{where}: неизвестные поля {sorted(extra)}")
        if ind.get("block") not in S.BLOCKS or str(iid).split(".")[0] != ind.get("block"):
            errors.append(f"{where}: block «{ind.get('block')}» не совпадает с префиксом id или не из {S.BLOCKS}")
        if blocks and ind.get("block") in blocks and blocks[ind["block"]].get("section") != ind.get("section"):
            errors.append(f"{where}: section «{ind.get('section')}» не равен разделу блока")
        if ind.get("period_type") not in S.PERIOD_TYPES:
            errors.append(f"{where}: period_type «{ind.get('period_type')}»")
        for key, allowed in (("periodicity", S.PERIODICITIES), ("allowed_kinds", S.KINDS),
                             ("geo_levels", S.GEO_LEVELS)):
            vals = ind.get(key)
            if not isinstance(vals, list) or not vals or any(v not in allowed for v in vals):
                errors.append(f"{where}: {key}={vals} не подмножество {allowed}")
        dims = ind.get("dims")
        known = set(S.DIMS_CLOSED) | set(S.DIMS_PATTERN) | set(S.DIMS_OPEN)
        if not isinstance(dims, list) or any(d not in known for d in dims):
            errors.append(f"{where}: dims={dims} содержит неизвестный ключ разреза")
        if ind.get("priority") not in S.PRIORITIES:
            errors.append(f"{where}: priority «{ind.get('priority')}»")
        for key in ("additive", "kpi", "map"):
            if not isinstance(ind.get(key), bool):
                errors.append(f"{where}: {key} должен быть true/false")
        b = ind.get("bounds")
        if b is not None and not (isinstance(b, list) and len(b) == 2):
            errors.append(f"{where}: bounds должен быть null или [min, max]")
        so = ind.get("scenario_order")
        if so not in (None, *S.SCENARIO_ORDERS):
            errors.append(f"{where}: scenario_order «{so}»")
        if so is not None and ind.get("block") != "fct":
            errors.append(f"{where}: scenario_order только у fct.*")
        if not isinstance(ind.get("unit"), str) or not ind.get("unit"):
            errors.append(f"{where}: пустая unit")
    return errors


def schema_id_ok(iid) -> bool:
    return isinstance(iid, str) and bool(S.RE_INDICATOR_ID.match(iid))


def schema_fields(ind: dict) -> list[str]:
    return S.CATALOG_FIELDS
