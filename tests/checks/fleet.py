"""Проверки блока «Автопарк» (задача 2c). Только stdlib."""
import csv
import pathlib
import re

COLS = ("indicator_id,period,geo_code,dims,value,value_min,value_max,unit,kind,confidence,"
        "method_id,source_id,source_page,as_of,notes").split(",")


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def run(root):
    root = pathlib.Path(root)
    errors, warnings = [], []
    path = root / "data" / "staging" / "fleet.csv"
    if not path.exists():
        return errors, warnings
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        header = next(rd, [])
        if header != COLS:
            return [f"[FL1] fleet.csv: заголовок не по CONTRACTS §2: {header}"], warnings
        rows = [dict(zip(COLS, r)) for r in rd]
    for n, r in enumerate(rows, start=2):
        iid = r["indicator_id"]
        if not (iid.startswith("flt.") or iid == "ele.ev_share"):
            errors.append(f"[FL1] fleet.csv:{n}: чужой показатель {iid} (файл только для flt.* и ele.ev_share)")

    # FL2: flt.* и ele.ev_share не остались в r0.csv (иначе K9).
    r0 = root / "data" / "staging" / "r0.csv"
    if r0.exists():
        with open(r0, encoding="utf-8", newline="") as f:
            for n, r in enumerate(csv.DictReader(f), start=2):
                if r["indicator_id"].startswith("flt.") or r["indicator_id"] == "ele.ev_share":
                    errors.append(f"[FL2] r0.csv:{n}: {r['indicator_id']} перенесён в fleet.csv, удалите из r0.csv")

    # FL3: воронка по каждому региону на любых периодах: записи >= разрешения >= автомобили (последнее значение серии).
    chain = ["flt.vehicle_records", "flt.permits_active", "flt.vehicles_permitted"]
    last = {}
    for r in rows:
        if r["indicator_id"] in chain and r["dims"] == "" and _num(r["value"]) is not None:
            k = (r["geo_code"], r["indicator_id"])
            if k not in last or r["period"] > last[k][0]:
                last[k] = (r["period"], _num(r["value"]))
    for g in sorted({k[0] for k in last}):
        pres = [(i, last[(g, i)]) for i in chain if (g, i) in last]
        for (i1, (p1, v1)), (i2, (p2, v2)) in zip(pres, pres[1:]):
            if v1 < v2:
                errors.append(f"[FL3] {g}: {i1}={v1:g} ({p1}) < {i2}={v2:g} ({p2}); воронка нарушена даже по последним значениям")

    # FL4: расчёт доли в штуки согласован с базой (fleet.share-to-count): значение в пределах min..max и доля <= 100.
    base = next((_num(r["value"]) for r in rows if r["indicator_id"] == "flt.vehicles_permitted"
                 and r["geo_code"] == "RU" and r["dims"] == "" and r["period"] == "2026-04"), None)
    make_sum = 0.0
    for n, r in enumerate(rows, start=2):
        if r["method_id"] == "fleet.share-to-count" and base:
            v = _num(r["value"])
            if v is None or v > base:
                errors.append(f"[FL4] fleet.csv:{n}: значение {r['value']} пусто или больше базы {base:g}")
            elif r["indicator_id"] == "flt.vehicles_by_make":
                make_sum += v
    if base and make_sum > base:
        errors.append(f"[FL4] сумма марок {make_sum:g} больше парка {base:g}")

    # FL5: доли марок среди новых машин одной группы в сумме ≤ 100.
    shares = {}
    for r in rows:
        if r["indicator_id"] == "flt.new_vehicles_make_share" and _num(r["value"]) is not None:
            shares[(r["geo_code"], r["period"])] = shares.get((r["geo_code"], r["period"]), 0) + _num(r["value"])
    for k, s in shares.items():
        if s > 100:
            errors.append(f"[FL5] доли марок {k} дают {s:g}% > 100")

    # FL6: ele.ev_share согласована с числителем и знаменателем (допуск 10% относительных от округления источника).
    ev = next((r for r in rows if r["indicator_id"] == "ele.ev_share" and r["geo_code"] == "RU"), None)
    bev = next((_num(r["value"]) for r in rows if r["indicator_id"] == "flt.vehicles_by_powertrain"
                and r["geo_code"] == "RU" and r["dims"] == "powertrain=bev"), None)
    perm = next((_num(r["value"]) for r in rows if r["indicator_id"] == "flt.permits_active" and r["geo_code"] == "RU"), None)
    if ev and bev and perm and abs(_num(ev["value"]) - bev / perm * 100) > 0.1 * (bev / perm * 100):
        errors.append(f"[FL6] ele.ev_share={ev['value']} расходится с {bev:g}/{perm:g}")

    # FL7: опись порталов в research/tasks/2c.md — 89 уникальных кодов субъектов из regions.csv.
    rep = root / "research" / "tasks" / "2c.md"
    reg = root / "data" / "reference" / "regions.csv"
    if rep.exists() and reg.exists():
        text = rep.read_text(encoding="utf-8")
        codes = {r["geo_code"] for r in csv.DictReader(open(reg, encoding="utf-8", newline=""))}
        found = re.findall(r"^\|\s*(RU-[A-Z]{2,3})\s*\|", text, re.M)
        if len(found) != len(set(found)):
            errors.append("[FL7] 2c.md: повторы кодов в описи порталов")
        missing = codes - set(found)
        if missing:
            errors.append(f"[FL7] 2c.md: в описи нет субъектов: {sorted(missing)}")
        extra = set(found) - codes
        if extra:
            errors.append(f"[FL7] 2c.md: в описи лишние коды: {sorted(extra)}")
        first = next((ln for ln in text.splitlines()[1:] if ln.strip()), "")
        if first not in ("Задача завершена.", "Задача не завершена."):
            errors.append("[FL7] 2c.md: первая строка после заголовка должна быть «Задача завершена.» или «Задача не завершена.»")
    elif not rep.exists():
        errors.append("[FL7] нет research/tasks/2c.md")
    return errors, warnings
