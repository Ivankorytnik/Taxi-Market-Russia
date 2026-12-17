"""G3: проверка data/reference/vehicles.csv (задача 1c). Только stdlib."""
import csv
import pathlib
import re

COLS = ("model_id,make_id,make_name,model_name,aliases,vehicle_class,powertrain,"
        "brand_country,assembly_in_ru,localization_status,localization_listed_from,"
        "localization_source_id,notes").split(",")
CLASSES = {"A", "B", "C", "D", "E", "J", "M", "unknown"}
POWER = {"ice", "hev", "phev", "erev", "bev", "cng", "lpg", "unknown"}
ASM = {"да", "нет", "нет данных"}
STATUS = {"listed", "not_listed", "unknown"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SID = re.compile(r"^[a-z0-9]+\.[a-z0-9][a-z0-9-]{1,60}$")


def _registry_ids(root):
    ids = set()
    for p in (root / "sources" / "registry").glob("*.csv"):
        with open(p, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                ids.add(row.get("source_id", ""))
    return ids


def run(root):
    errors, warnings = [], []
    path = pathlib.Path(root) / "data" / "reference" / "vehicles.csv"
    if not path.exists():
        return errors, warnings  # справочник ещё не влит
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        header = next(rd, [])
        if header != COLS:
            return [f"[G3] vehicles.csv: заголовок не по CONTRACTS §8: {header}"], warnings
        rows = list(rd)
    reg = _registry_ids(pathlib.Path(root))
    seen = set()
    for n, r in enumerate(rows, start=2):
        if len(r) != len(COLS):
            errors.append(f"[G3] vehicles.csv:{n}: {len(r)} столбцов вместо {len(COLS)}")
            continue
        d = dict(zip(COLS, r))
        mid = d["model_id"]
        if mid in seen:
            errors.append(f"[G3] vehicles.csv:{n}: дубль model_id {mid}")
        seen.add(mid)
        if not re.fullmatch(r"[a-z0-9-]+", d["make_id"]) or not mid.startswith(d["make_id"] + "."):
            errors.append(f"[G3] vehicles.csv:{n}: model_id {mid} не начинается с make_id.")
        elif not mid[len(d["make_id"]) + 1:]:
            errors.append(f"[G3] vehicles.csv:{n}: пустой слаг модели в {mid}")
        for col in ("make_name", "model_name"):
            if not d[col].strip():
                errors.append(f"[G3] vehicles.csv:{n}: пустой {col}")
        if d["vehicle_class"] not in CLASSES:
            errors.append(f"[G3] vehicles.csv:{n}: vehicle_class {d['vehicle_class']!r}")
        if d["powertrain"] not in POWER:
            errors.append(f"[G3] vehicles.csv:{n}: powertrain {d['powertrain']!r}")
        if d["assembly_in_ru"] not in ASM:
            errors.append(f"[G3] vehicles.csv:{n}: assembly_in_ru {d['assembly_in_ru']!r}")
        st = d["localization_status"]
        if st not in STATUS:
            errors.append(f"[G3] vehicles.csv:{n}: localization_status {st!r}")
        if st == "listed":
            if not DATE.match(d["localization_listed_from"]):
                errors.append(f"[G3] vehicles.csv:{n}: listed без даты ГГГГ-ММ-ДД ({mid})")
            if not d["localization_source_id"]:
                errors.append(f"[G3] vehicles.csv:{n}: listed без localization_source_id ({mid})")
        elif d["localization_listed_from"]:
            warnings.append(f"[G3] vehicles.csv:{n}: дата при статусе {st} ({mid})")
        sid = d["localization_source_id"]
        if sid:
            if not SID.match(sid):
                errors.append(f"[G3] vehicles.csv:{n}: формат source_id {sid!r}")
            elif sid not in reg:
                errors.append(f"[G3] vehicles.csv:{n}: source_id {sid} нет в реестре")
    return errors, warnings
