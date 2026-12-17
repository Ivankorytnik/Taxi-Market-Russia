"""Проверки данных по CONTRACTS.md §12: K1–K14, R1–R3 (через registry), M1, I1–I4, SN1.

Только стандартная библиотека на верхнем уровне: модуль вызывается из tests/check_repo.py.
Каталог передаётся словарём (из indicators.yml в конвейере, из catalog.json в check_repo).
Каждое сообщение начинается с кода проверки в квадратных скобках.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from pipeline import catalog as catalog_mod, io, registry, schema as S
from pipeline.reference import Reference


# ── вспомогательное ──────────────────────────────────────────────────────────────
def num(s: str) -> float | None:
    return float(s) if s != "" and S.RE_NUMBER.match(s) else None


def staging_files(root: Path) -> list[Path]:
    d = Path(root) / S.STAGING_DIR
    return sorted(p for p in d.glob("*.csv") if p.name != S.REGULATIONS_STAGING) if d.is_dir() else []


def split_ids(s: str) -> list[str]:
    return [x for x in s.split(";") if x]


class Ctx:
    def __init__(self, root: Path, catalog: dict, today: date | None = None):
        self.root = Path(root)
        self.cat = catalog_mod.by_id(catalog)
        self.sources = registry.source_ids(self.root)
        self.ref = Reference(self.root)
        self.today = today or date.today()
        self.unchecked: dict[tuple[str, str], int] = defaultdict(int)  # (файл, справочник) → число значений

    def flush_unchecked(self) -> list[str]:
        out = []
        for (rel, what), n in sorted(self.unchecked.items()):
            code = "K5" if what in ("vehicles.csv", "aggregators.csv") else "K4"
            out.append(f"[{code}] {rel}: справочника {what} ещё нет — {n} знач. проверено только по формату")
        return out


# ── проверки одной строки ────────────────────────────────────────────────────────
def check_row(r: dict, where: str, rel: str, ctx: Ctx, errors: list[str]) -> None:
    def err(code: str, msg: str) -> None:
        errors.append(f"[{code}] {where}: {msg}")

    if "__ragged__" in r:
        err("K1", f"неверное число столбцов ({r['__ragged__']} вместо {len(S.INDICATOR_COLUMNS)})")
        return
    iid, period, geo, dims = r["indicator_id"], r["period"], r["geo_code"], r["dims"]
    ind = ctx.cat.get(iid)
    if ind is None:
        err("K2", f"indicator_id «{iid}» нет в каталоге")
        return

    # K3. Период
    pk = S.period_kind(period)
    if pk is None:
        err("K3", f"period «{period}» не по §3")
    elif not S.period_allowed(ind["period_type"], ind["periodicity"], pk):
        err("K3", f"период «{period}» ({pk}) недопустим для {iid}: {ind['period_type']}, {ind['periodicity']}")

    # K4. Территория
    lvl = S.geo_level(geo)
    if lvl is None:
        err("K4", f"geo_code «{geo}» не по §4.1")
    else:
        if lvl not in ind["geo_levels"]:
            err("K4", f"уровень {lvl} («{geo}») не разрешён для {iid}: {ind['geo_levels']}")
        known = ctx.ref.geo_known(geo, lvl)
        if known is False:
            err("K4", f"код «{geo}» не найден в справочнике")
        elif known is None:
            ctx.unchecked[(rel, {"fd": "federal_districts.csv", "region": "regions.csv",
                                 "city": "cities.csv"}[lvl])] += 1

    # K5. Разрезы
    pd = S.parse_dims(dims)
    if pd is None:
        err("K5", f"dims «{dims}» не в формате ключ=значение;ключ=значение")
    else:
        keys = [k for k, _ in pd]
        if keys != sorted(keys):
            err("K5", f"ключи dims «{dims}» не по алфавиту")
        if len(set(keys)) != len(keys):
            err("K5", f"повтор ключа в dims «{dims}»")
        for k, v in pd:
            if k not in ind["dims"]:
                err("K5", f"ключ «{k}» не разрешён для {iid} (dims каталога: {ind['dims']})")
                continue
            if k in S.DIMS_CLOSED:
                if v not in S.DIMS_CLOSED[k]:
                    err("K5", f"значение «{k}={v}» не из словаря {S.DIMS_CLOSED[k]}")
            elif k in S.DIMS_PATTERN:
                if not S.DIMS_PATTERN[k].match(v):
                    err("K5", f"значение «{k}={v}» не по шаблону")
            elif k in S.DIMS_OPEN:
                if not S.DIMS_OPEN[k].match(v):
                    err("K5", f"значение «{k}={v}» не по формату id")
                else:
                    known = ctx.ref.dim_known(k, v)
                    if known is False:
                        err("K5", f"«{k}={v}» нет в справочнике")
                    elif known is None:
                        ctx.unchecked[(rel, S.DIMS_REFERENCE[k][0])] += 1
        if "model" in keys and "make" in ind["dims"] and "make" not in keys:
            err("K5", "вместе с model пишется и make")

    # K6. Единица
    if r["unit"] != ind["unit"]:
        err("K6", f"unit «{r['unit']}» ≠ «{ind['unit']}» из каталога")

    value, vmin, vmax = num(r["value"]), num(r["value_min"]), num(r["value_max"])
    for col, v in (("value", r["value"]), ("value_min", r["value_min"]), ("value_max", r["value_max"])):
        if v != "" and num(v) is None:
            err("K11", f"{col} «{v}» не число (точка, без единиц и разделителей)")

    # K14. as_of (для всех строк)
    if not S.valid_date(r["as_of"]):
        err("K14", f"as_of «{r['as_of']}» не ГГГГ-ММ-ДД")
    elif date.fromisoformat(r["as_of"]) > ctx.today:
        err("K14", f"as_of {r['as_of']} позже сегодняшней даты {ctx.today}")

    # K13. «Нет данных»
    if r["value"] == "":
        if not r["notes"].startswith(S.NO_DATA_PREFIX):
            err("K13", f"пустое value, а notes не начинается с «{S.NO_DATA_PREFIX}»")
        for col in ("value_min", "value_max", "kind", "confidence"):
            if r[col] != "":
                err("K13", f"в строке «нет данных» должно быть пусто {col}")
        for sid in split_ids(r["source_id"]):
            if sid not in ctx.sources:
                err("K8", f"source_id «{sid}» нет в реестре")
        return

    # K7. Тип и достоверность
    if r["kind"] not in S.KINDS:
        err("K7", f"kind «{r['kind']}» не из {S.KINDS}")
    elif r["kind"] not in ind["allowed_kinds"]:
        err("K7", f"kind «{r['kind']}» не разрешён для {iid}: {ind['allowed_kinds']}")
    if r["confidence"] not in S.CONFIDENCES:
        err("K7", f"confidence «{r['confidence']}» не из {S.CONFIDENCES}")

    # K8. Источники
    sids = split_ids(r["source_id"])
    if not sids:
        err("K8", "пустой source_id")
    for sid in sids:
        if not S.RE_SOURCE_ID.match(sid):
            err("K8", f"source_id «{sid}» не по шаблону")
        elif sid not in ctx.sources:
            err("K8", f"source_id «{sid}» нет в реестре")

    # K10. Оценка
    if r["kind"] == "оценка":
        for col in ("value_min", "value_max", "method_id"):
            if r[col] == "":
                err("K10", f"оценка без {col}")
        if vmin is not None and vmax is not None and value is not None:
            if vmin == vmax and S.ONE_METHOD not in r["notes"]:
                err("K10", f"min=max=value, но в notes нет «{S.ONE_METHOD}»")

    # K11. Диапазон и границы каталога
    if value is not None:
        if vmin is not None and vmin > value:
            err("K11", f"value_min {r['value_min']} > value {r['value']}")
        if vmax is not None and vmax < value:
            err("K11", f"value_max {r['value_max']} < value {r['value']}")
        if vmin is not None and vmax is not None and vmin > vmax:
            err("K11", "value_min > value_max")
        b = ind.get("bounds")
        if b:
            lo, hi = b
            for col, v in (("value", value), ("value_min", vmin), ("value_max", vmax)):
                if v is None:
                    continue
                if lo is not None and v < lo or hi is not None and v > hi:
                    err("K11", f"{col} {v:g} вне bounds {b} каталога")

    # K12. Ноль
    if value == 0 and S.ZERO_CONFIRMED not in r["notes"]:
        err("K12", f"нулевое значение без «{S.ZERO_CONFIRMED}» в notes (Д5)")

    # K14. method_id / source_page
    if r["kind"] in ("расчёт", "оценка") and r["method_id"] == "":
        err("K14", f"{r['kind']} без method_id")
    if r["method_id"] and not S.RE_METHOD_ID.match(r["method_id"]):
        err("K14", f"method_id «{r['method_id']}» не по шаблону <файл>.<метод>")
    if r["kind"] == "факт" and r["source_page"] == "":
        err("K14", "факт без source_page")


# ── файлы ────────────────────────────────────────────────────────────────────────
def check_indicator_file(path: Path, ctx: Ctx, errors: list[str]) -> list[tuple[str, int, dict]]:
    rel = str(path.relative_to(ctx.root))
    header, rows = io.read_csv(path)
    if header != S.INDICATOR_COLUMNS:
        errors.append(f"[K1] {rel}: столбцы {header} вместо {S.INDICATOR_COLUMNS}")
        return []
    out = []
    for n, r in enumerate(rows, start=2):
        check_row(r, f"{rel}:{n}", rel, ctx, errors)
        if "__ragged__" not in r:
            out.append((rel, n, r))
    return out


def key_of(r: dict) -> tuple[str, str, str, str]:
    return r["indicator_id"], r["period"], r["geo_code"], r["dims"]


def check_unique(entries: list[tuple[str, int, dict]], label: str, errors: list[str]) -> None:
    """K9. Уникальность ключа (indicator_id, period, geo_code, dims) по объединению файлов."""
    seen: dict[tuple, str] = {}
    for rel, n, r in entries:
        k = key_of(r)
        if k in seen:
            errors.append(f"[K9] {rel}:{n}: повтор ключа {k} ({label}); первая строка — {seen[k]}")
        else:
            seen[k] = f"{rel}:{n}"


# ── инварианты ───────────────────────────────────────────────────────────────────
def check_invariants(entries: list[tuple[str, int, dict]], cat: dict[str, dict]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    rows = [(rel, n, r) for rel, n, r in entries if r["indicator_id"] in cat and num(r["value"]) is not None]

    # I1. Воронка по корзинам b (только итоговые строки без разрезов)
    chain = ["flt.vehicle_records", "flt.permits_active", "flt.vehicles_permitted", "flt.vehicles_on_line"]
    last: dict[tuple, tuple[str, float, str]] = {}  # (geo, bucket, ind) → (period, value, where)
    for rel, n, r in rows:
        if r["indicator_id"] not in chain or r["dims"] != "":
            continue
        b = S.quarter_bucket(r["period"]) if cat[r["indicator_id"]]["period_type"] == "point" else None
        if not b:
            continue
        k = (r["geo_code"], b, r["indicator_id"])
        if k not in last or r["period"] > last[k][0]:
            last[k] = (r["period"], num(r["value"]), f"{rel}:{n}")
    groups = {(g, b) for g, b, _ in last}
    for g, b in sorted(groups):
        present = [(i, last[(g, b, i)]) for i in chain if (g, b, i) in last]
        for (i1, (_, v1, w1)), (i2, (_, v2, w2)) in zip(present, present[1:]):
            if v1 < v2:
                errors.append(f"[I1] {g} {b}: {i1}={v1:g} < {i2}={v2:g} (воронка: записи ≥ разрешения ≥ "
                              f"автомобили ≥ на линии); {w1}, {w2}")

    # I2. Аддитивность: регионы ≤ РФ, города ≤ субъект
    series: dict[tuple, dict[str, float]] = defaultdict(dict)  # (ind, period, dims) → geo → value
    for _, _, r in rows:
        if cat[r["indicator_id"]]["additive"]:
            series[(r["indicator_id"], r["period"], r["dims"])][r["geo_code"]] = num(r["value"])
    for (iid, period, dims), geos in sorted(series.items()):
        regions = {g: v for g, v in geos.items() if S.RE_GEO_REGION.match(g)}
        if "RU" in geos and regions:
            s = sum(regions.values())
            if s > geos["RU"] * S.I2_TOLERANCE:
                errors.append(f"[I2] {iid} {period} [{dims}]: сумма регионов {s:g} > РФ {geos['RU']:g} × 1,005")
        by_region: dict[str, float] = defaultdict(float)
        for g, v in geos.items():
            if S.RE_GEO_CITY.match(g):
                by_region[g.split(".")[0]] += v
        for reg, s in sorted(by_region.items()):
            if reg in geos and s > geos[reg] * S.I2_TOLERANCE:
                errors.append(f"[I2] {iid} {period} [{dims}]: сумма городов {s:g} > {reg} {geos[reg]:g} × 1,005")

    # I3. Скачок > 50 % к предыдущему кварталу/году (предупреждение)
    ser: dict[tuple, dict[str, tuple[float, str, str]]] = defaultdict(dict)
    for rel, n, r in rows:
        if S.period_kind(r["period"]) in ("year", "quarter"):
            ser[(r["indicator_id"], r["geo_code"], r["dims"])][r["period"]] = (num(r["value"]), r["notes"], f"{rel}:{n}")
    for (iid, geo, dims), per in sorted(ser.items()):
        for p, (v, notes, where) in sorted(per.items()):
            prev = _prev_period(p)
            if prev in per and per[prev][0] > 0 and abs(v / per[prev][0] - 1) > S.I3_JUMP and S.JUMP_CHECKED not in notes:
                warnings.append(f"[I3] {where}: {iid} {geo} [{dims}] {prev}→{p}: "
                                f"{per[prev][0]:g}→{v:g} (скачок > 50 %, нет «{S.JUMP_CHECKED}» в notes)")

    # I4. Порядок сценариев
    scen: dict[tuple, dict[str, float]] = defaultdict(dict)
    for _, _, r in rows:
        order = cat[r["indicator_id"]].get("scenario_order")
        pd = S.parse_dims(r["dims"]) or []
        sc = dict(pd).get("scenario")
        if order and sc:
            rest = ";".join(f"{k}={v}" for k, v in pd if k != "scenario")
            scen[(r["indicator_id"], r["period"], r["geo_code"], rest)][sc] = num(r["value"])
    for (iid, period, geo, rest), vals in sorted(scen.items()):
        order = cat[iid]["scenario_order"]
        seq = ["pess", "base", "opt"] if order == "asc" else ["opt", "base", "pess"]
        present = [(s, vals[s]) for s in seq if s in vals]
        for (s1, v1), (s2, v2) in zip(present, present[1:]):
            if v1 > v2:
                errors.append(f"[I4] {iid} {period} {geo} [{rest}]: {s1}={v1:g} > {s2}={v2:g} при scenario_order={order}")
    return errors, warnings


def _prev_period(p: str) -> str:
    m = S.RE_QUARTER.match(p)
    if m:
        y, q = int(m[1]), int(m[2])
        return f"{y - 1}Q4" if q == 1 else f"{y}Q{q - 1}"
    return str(int(p) - 1)


# ── методики (M1) ────────────────────────────────────────────────────────────────
def check_methods(root: Path, method_ids: dict[str, str]) -> list[str]:
    errors = []
    cache: dict[str, str | None] = {}
    for mid, where in sorted(method_ids.items()):
        if not S.RE_METHOD_ID.match(mid):
            continue  # формат ловит K14
        fname = mid.split(".")[0]
        if fname not in cache:
            p = Path(root) / S.METHODOLOGY_DIR / f"{fname}.md"
            cache[fname] = p.read_text(encoding="utf-8") if p.is_file() else None
        text = cache[fname]
        if text is None:
            errors.append(f"[M1] {where}: method_id «{mid}»: нет файла methodology/{fname}.md")
        elif not re.search(rf"^method_id:\s*{re.escape(mid)}\s*$", text, flags=re.M):
            errors.append(f"[M1] {where}: method_id «{mid}» не найден строкой «method_id: {mid}» в methodology/{fname}.md")
    return errors


# ── нормы ────────────────────────────────────────────────────────────────────────
def check_regulations(path: Path, root: Path, sources: set[str], label: str) -> list[str]:
    errors = []
    rel = str(path.relative_to(root))
    header, rows = io.read_csv(path)
    if header != S.REGULATION_COLUMNS:
        return [f"[K1] {rel}: столбцы {header} вместо {S.REGULATION_COLUMNS}"]
    seen = set()
    for n, r in enumerate(rows, start=2):
        w = f"{rel}:{n}"
        if "__ragged__" in r:
            errors.append(f"[K1] {w}: неверное число столбцов")
            continue
        if not S.RE_NORM_ID.match(r["norm_id"]):
            errors.append(f"[RG1] {w}: norm_id «{r['norm_id']}» не по шаблону")
        for col, allowed in (("level", S.REG_LEVELS), ("topic", S.REG_TOPICS), ("doc_type", S.REG_DOC_TYPES),
                             ("status", S.REG_STATUSES)):
            if r[col] not in allowed:
                errors.append(f"[RG1] {w}: {col} «{r[col]}» не из словаря")
        if S.geo_level(r["geo_code"]) not in ("country", "region", "city"):
            errors.append(f"[RG1] {w}: geo_code «{r['geo_code']}»")
        for col in ("title", "summary"):
            if not r[col].strip():
                errors.append(f"[RG1] {w}: пустое {col}")
        if len(r["summary"]) > 300:
            errors.append(f"[RG1] {w}: summary длиннее 300 символов")
        for col in ("adopted", "effective_from", "effective_to"):
            if r[col] and not S.RE_DATE_LOOSE.match(r[col]):
                errors.append(f"[RG1] {w}: {col} «{r[col]}» не ГГГГ[-ММ[-ДД]]")
        if not S.valid_date(r["as_of"]):
            errors.append(f"[RG1] {w}: as_of «{r['as_of']}»")
        if r["source_id"] not in sources:
            errors.append(f"[RG1] {w}: source_id «{r['source_id']}» нет в реестре")
        k = (r["norm_id"], r["geo_code"])
        if k in seen:
            errors.append(f"[RG1] {w}: повтор ключа (norm_id, geo_code) {k}")
        seen.add(k)
    return errors


# ── снимки ───────────────────────────────────────────────────────────────────────
def check_snapshots(root: Path) -> list[str]:
    """SN1. snapshots/*/MANIFEST.json: sha256 всех файлов совпадают, лишних файлов нет."""
    errors = []
    d = Path(root) / S.SNAPSHOTS_DIR
    if not d.is_dir():
        return errors
    for snap in sorted(p for p in d.iterdir() if p.is_dir()):
        mf = snap / "MANIFEST.json"
        rel = snap.relative_to(root)
        if not mf.is_file():
            errors.append(f"[SN1] {rel}: нет MANIFEST.json")
            continue
        manifest = json.loads(mf.read_text(encoding="utf-8"))
        listed = {f["path"]: f["sha256"] for f in manifest.get("files", [])}
        for p, h in sorted(listed.items()):
            fp = snap / p
            if not fp.is_file():
                errors.append(f"[SN1] {rel}: файл {p} из манифеста отсутствует")
            elif registry.sha256_file(fp) != h:
                errors.append(f"[SN1] {rel}: {p} изменён (sha256 не совпадает; снимки неизменяемы)")
        actual = {str(p.relative_to(snap)) for p in snap.rglob("*") if p.is_file()} - {"MANIFEST.json"}
        for p in sorted(actual - set(listed)):
            errors.append(f"[SN1] {rel}: файл {p} не внесён в манифест")
    return errors


# ── всё вместе ───────────────────────────────────────────────────────────────────
def run_all(root: Path, catalog: dict, today: date | None = None,
            with_catalog_check: bool = True, check_published: bool = True) -> tuple[list[str], list[str]]:
    root = Path(root)
    errors: list[str] = []
    warnings: list[str] = []
    if with_catalog_check:
        errors += catalog_mod.check_catalog(catalog)
    ctx = Ctx(root, catalog, today)
    e, w = registry.check(root)
    errors += e
    warnings += w
    errors += ctx.ref.columns_errors

    staged: list[tuple[str, int, dict]] = []
    for p in staging_files(root):
        staged += check_indicator_file(p, ctx, errors)
    check_unique(staged, "staging", errors)

    pub = root / S.PUBLISHED_DIR / "indicators.csv"
    published: list[tuple[str, int, dict]] = []
    if check_published and pub.is_file():
        published = check_indicator_file(pub, ctx, errors)
        check_unique(published, "published", errors)

    for name, cols in (("sources.csv", S.SOURCE_COLUMNS), ("regulations.csv", S.REGULATION_COLUMNS)):
        p = root / S.PUBLISHED_DIR / name
        if check_published and p.is_file() and io.read_csv(p)[0] != cols:
            errors.append(f"[K1] data/published/{name}: столбцы не по контракту")

    reg_stage = root / S.STAGING_DIR / S.REGULATIONS_STAGING
    if reg_stage.is_file():
        errors += check_regulations(reg_stage, root, ctx.sources, "staging")
    reg_pub = root / S.PUBLISHED_DIR / "regulations.csv"
    if check_published and reg_pub.is_file():
        errors += check_regulations(reg_pub, root, ctx.sources, "published")

    # инварианты и методики: по staging (то, что войдёт в publish), иначе по published
    basis = staged if staged else published
    e, w = check_invariants(basis, ctx.cat)
    errors += e
    warnings += w
    methods: dict[str, str] = {}
    for rel, n, r in staged + published:
        if r["method_id"]:
            methods.setdefault(r["method_id"], f"{rel}:{n}")
    errors += check_methods(root, methods)
    errors += check_snapshots(root)
    warnings += ctx.flush_unchecked()
    return errors, warnings


def run(args) -> int:
    """Команда `pipeline validate`."""
    root = Path(args.root)
    catalog = catalog_mod.load_yaml(root)
    errors, warnings = run_all(root, catalog)
    for w in warnings:
        print(f"Предупреждение: {w}")
    if errors:
        print(f"Найдено ошибок: {len(errors)}")
        print("\n".join(errors))
        return 1
    print("validate: ошибок нет" + (f", предупреждений: {len(warnings)}" if warnings else ""))
    return 0
