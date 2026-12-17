"""Проверка G1 (CONTRACTS.md §12): справочник субъектов data/reference/regions.csv."""
import csv
import re
from pathlib import Path

COLUMNS = ("geo_code,iso_official,name_ru,name_short,subject_type,fd_code,oktmo,okato,population_2025,"
           "population_2026,population_source_id,on_map,capital_geo_code,notes").split(",")
PROJECT = {"RU-CR", "RU-SEV", "RU-DON", "RU-LUG", "RU-ZAP", "RU-KHE"}
NO_MAP = {"RU-DON", "RU-LUG", "RU-ZAP", "RU-KHE"}
TYPES = {"республика", "край", "область", "город федерального значения", "автономная область", "автономный округ"}
FDS = {"FD-CEN", "FD-NWE", "FD-SOU", "FD-NCA", "FD-VOL", "FD-URA", "FD-SIB", "FD-FEA"}
CODE_RE = re.compile(r"^RU-[A-Z]{2,3}$")
RF_2025 = 146028325  # Росстат, 01.01.2025, предварительно (без ДНР, ЛНР, Запорожской, Херсонской)


def _read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def run(root):
    errors, warnings = [], []
    root = Path(root)
    p = root / "data/reference/regions.csv"
    if not p.exists():
        return ["[G1] нет data/reference/regions.csv"], warnings
    rows = _read(p)
    if rows[0] != COLUMNS:
        return ["[G1] regions.csv: заголовок не соответствует CONTRACTS.md §8"], warnings
    body = rows[1:]
    for i, r in enumerate(body, 2):
        if len(r) != len(COLUMNS):
            errors.append(f"[G1] regions.csv:{i}: {len(r)} столбцов вместо {len(COLUMNS)}")
    if errors:
        return errors, warnings
    recs = [dict(zip(COLUMNS, r)) for r in body]
    if len(recs) != 89:
        errors.append(f"[G1] regions.csv: {len(recs)} строк вместо 89")
    codes = [r["geo_code"] for r in recs]
    if len(set(codes)) != len(codes):
        errors.append("[G1] regions.csv: коды не уникальны")
    fd_path = root / "data/reference/federal_districts.csv"
    fds = set(FDS)
    if fd_path.exists():
        fd_rows = _read(fd_path)
        if fd_rows[0] != ["geo_code", "name_ru", "source_id", "notes"] or len(fd_rows) != 9:
            errors.append("[G1] federal_districts.csv: нужны 8 строк и столбцы geo_code,name_ru,source_id,notes")
        else:
            fds = {r[0] for r in fd_rows[1:]}
            if fds != FDS:
                errors.append("[G1] federal_districts.csv: коды округов не по §4.1")
    else:
        errors.append("[G1] нет data/reference/federal_districts.csv")
    n_iso = n_map = 0
    seen_oktmo = {}
    for r in recs:
        c = r["geo_code"]
        if not CODE_RE.match(c):
            errors.append(f"[G1] {c}: формат кода")
        if r["iso_official"] not in ("0", "1"):
            errors.append(f"[G1] {c}: iso_official ∈ 0/1")
        if (r["iso_official"] == "0") != (c in PROJECT):
            errors.append(f"[G1] {c}: iso_official не соответствует списку кодов проекта §4.1")
        n_iso += r["iso_official"] == "1"
        if r["fd_code"] not in fds:
            errors.append(f"[G1] {c}: fd_code {r['fd_code']!r} нет в справочнике")
        if r["subject_type"] not in TYPES:
            errors.append(f"[G1] {c}: subject_type {r['subject_type']!r}")
        for col in ("name_ru", "name_short"):
            if not r[col]:
                errors.append(f"[G1] {c}: пустой {col}")
        if r["on_map"] not in ("0", "1"):
            errors.append(f"[G1] {c}: on_map ∈ 0/1")
        elif r["on_map"] == "1":
            n_map += 1
        if r["oktmo"]:
            if not re.fullmatch(r"\d{8}", r["oktmo"]):
                errors.append(f"[G1] {c}: oktmo — 8 цифр")
            seen_oktmo.setdefault(r["oktmo"], []).append(c)
        else:
            warnings.append(f"[G1] {c}: oktmo пуст")
        if r["okato"] and not re.fullmatch(r"\d{2}", r["okato"]):
            errors.append(f"[G1] {c}: okato — 2 цифры")
        for col in ("population_2025", "population_2026"):
            v = r[col]
            if v and (not v.isdigit() or int(v) <= 0):
                errors.append(f"[G1] {c}: {col} — целое > 0 или пусто (Д5)")
        if (r["population_2025"] or r["population_2026"]) and not r["population_source_id"]:
            errors.append(f"[G1] {c}: население без population_source_id (Д1)")
        if r["population_source_id"] and not r["population_source_id"].startswith("rgn."):
            warnings.append(f"[G1] {c}: population_source_id не из реестра rgn")
        cap = r["capital_geo_code"]
        if cap and not cap.startswith(c + "."):
            errors.append(f"[G1] {c}: capital_geo_code должен начинаться с «{c}.»")
    for k, v in seen_oktmo.items():
        if len(v) > 1:
            errors.append(f"[G1] oktmo {k} повторяется: {', '.join(v)}")
    if n_iso != 83:
        errors.append(f"[G1] iso_official=1: {n_iso} вместо 83")
    if n_map != 85:
        errors.append(f"[G1] on_map=1: {n_map} вместо 85")
    for c in NO_MAP:
        if any(r["geo_code"] == c and r["on_map"] != "0" for r in recs):
            warnings.append(f"[G1] {c}: ожидается on_map=0 (список подтверждает 1e)")
    # источники населения есть в реестре
    reg = root / "sources/registry/rgn.csv"
    if reg.exists():
        ids = {r[0] for r in _read(reg)[1:]}
        for r in recs:
            sid = r["population_source_id"]
            if sid and sid not in ids:
                errors.append(f"[G1] {r['geo_code']}: источник {sid} не найден в sources/registry/rgn.csv")
    else:
        errors.append("[G1] нет sources/registry/rgn.csv")
    # сумма населения против РФ (±0,5 %)
    total = sum(int(r["population_2025"]) for r in recs if r["population_2025"])
    n25 = sum(1 for r in recs if r["population_2025"])
    if n25 < 85:
        warnings.append(f"[G1] население 2025 есть у {n25} из 89 (нет данных по ДНР, ЛНР, Запорожской, Херсонской)")
    if abs(total / RF_2025 - 1) > 0.005:
        errors.append(f"[G1] сумма населения 2025 {total} расходится с РФ {RF_2025} более чем на 0,5 %")
    n26 = sum(1 for r in recs if r["population_2026"])
    if n26 == 0:
        warnings.append("[G1] население на 01.01.2026 не заполнено ни у одного субъекта")
    return errors, warnings


if __name__ == "__main__":
    import sys
    e, w = run(sys.argv[1] if len(sys.argv) > 1 else ".")
    for x in w:
        print("предупреждение:", x)
    for x in e:
        print("ОШИБКА:", x)
    print("G1: ошибок", len(e), "предупреждений", len(w))
    sys.exit(1 if e else 0)
