"""Данные атласа: чтение published/reference или синтетики и колоночный JSON по CONTRACTS.md §11.1 (Ф4).

TODO(Ф0): константы схемы заменить импортом из pipeline.schema.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

KINDS = ["факт", "расчёт", "оценка", "гипотеза"]
CONFS = ["высокая", "средняя", "низкая"]
# TODO(Ф0): заменить на pipeline.schema
SECTIONS_ORDER = ["market", "regions", "cities", "aggregators", "fleet", "renewal", "economics", "electrification",
                  "regulation", "forecast"]


class MissingData(SystemExit):
    """Нет входных файлов режима реальных данных."""


def _read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_real(root: Path) -> dict:
    """Читает data/published, data/reference, maps/regions.topo.json, methodology/*.md."""
    need = [root / "data/published/indicators.csv", root / "data/published/sources.csv",
            root / "data/published/catalog.json", root / "data/reference/regions.csv",
            root / "data/reference/cities.csv", root / "data/reference/federal_districts.csv",
            root / "maps/regions.topo.json"]
    missing = [str(p.relative_to(root)) for p in need if not p.is_file()]
    if missing:
        raise MissingData("Нет входных файлов для сборки на реальных данных: " + ", ".join(missing) +
                          ".\nЗапустите `python -m pipeline publish` (Ф0) и дождитесь справочников 1a/1b и карты 1e, "
                          "либо соберите предпросмотр с флагом --synthetic.")
    cat = json.loads((root / "data/published/catalog.json").read_text(encoding="utf-8"))
    catalog = cat["indicators"] if isinstance(cat, dict) else cat

    def opt(rel):
        p = root / rel
        return _read_csv(p) if p.is_file() else []

    methodology = []
    mdir = root / "methodology"
    if mdir.is_dir():
        for p in sorted(mdir.glob("*.md")):
            methodology.append((p.stem, p.read_text(encoding="utf-8")))
    return {"synthetic": False, "map_stub": False, "catalog": catalog,
            "rows": _read_csv(root / "data/published/indicators.csv"),
            "sources": _read_csv(root / "data/published/sources.csv"),
            "federal_districts": _read_csv(root / "data/reference/federal_districts.csv"),
            "regions": _read_csv(root / "data/reference/regions.csv"),
            "cities": _read_csv(root / "data/reference/cities.csv"),
            "vehicles": opt("data/reference/vehicles.csv"), "aggregators": opt("data/reference/aggregators.csv"),
            "regulations": opt("data/published/regulations.csv"),
            "topo": json.loads((root / "maps/regions.topo.json").read_text(encoding="utf-8")),
            "methodology": methodology, "data_as_of": None}


# --------------------------------------------------------------------------------------------------------------
_Q = re.compile(r"^(\d{4})Q([1-4])$")
_Y = re.compile(r"^\d{4}$")
_M = re.compile(r"^(\d{4})-(\d{2})$")
_D = re.compile(r"^(\d{4})-(\d{2})-\d{2}$")


def bucket(period: str, period_type: str):
    """Корзина периода `b` (§11.1)."""
    if _Q.match(period):
        return period
    if _Y.match(period):
        return period if period_type == "interval" else period + "Q4"
    if period_type == "point":
        m = _D.match(period) or _M.match(period)
        if m:
            return f"{m.group(1)}Q{(int(m.group(2)) - 1) // 3 + 1}"
    return None


def period_key(p: str):
    m = _Q.match(p)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    return (int(p[:4]), 0)


def _num(s):
    if s is None or s == "":
        return None
    v = float(s)
    return int(v) if v == int(v) and abs(v) < 1e15 else v


def parse_errata(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|") or set(line) <= set("|-: "):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 5 or cells[0] == "Дата":
            continue
        out.append({"date": cells[0], "file": cells[1], "was": cells[2], "now": cells[3], "reason": cells[4]})
    return out


def render_markdown(text: str) -> tuple[str, str]:
    """(заголовок, html). Сырой HTML в markdown отключён."""
    from markdown_it import MarkdownIt  # noqa: PLC0415
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    title = next((ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), "")
    return title, md.render(text)


def build_payload(ds: dict, period: str, root: Path, git_commit: str, built_at: str,
                  data_as_of: str | None = None) -> dict:
    catalog = ds["catalog"]
    ind_index = {c["id"]: i for i, c in enumerate(catalog)}
    ind_by_id = {c["id"]: c for c in catalog}

    dicts = {k: [] for k in ("period", "geo", "dims", "unit", "source", "method")}
    idx = {k: {} for k in dicts}
    dicts["dims"].append("")
    idx["dims"][""] = 0

    def di(kind, val):
        m = idx[kind]
        if val not in m:
            m[val] = len(dicts[kind])
            dicts[kind].append(val)
        return m[val]

    src_ids = {s["source_id"] for s in ds["sources"]}
    items = []
    for r in ds["rows"]:
        iid = r["indicator_id"]
        if iid not in ind_index:
            raise SystemExit(f"Неизвестный indicator_id в данных: {iid}")
        items.append((ind_index[iid], r["geo_code"], r.get("dims") or "", r["period"], r))
    items.sort(key=lambda t: (t[0], t[1], t[2], period_key(t[3]) if (_Q.match(t[3]) or _Y.match(t[3])) else (int(t[3][:4]), 0), t[3]))

    cols = {k: [] for k in ("i", "p", "g", "d", "v", "lo", "hi", "k", "c", "s", "m", "pg", "n", "b")}
    periods_seen = set()
    for ii, geo, dims, per, r in items:
        pt = ind_by_id[catalog[ii]["id"]]["period_type"]
        v = _num(r.get("value"))
        cols["i"].append(ii)
        cols["p"].append(di("period", per))
        cols["g"].append(di("geo", geo))
        cols["d"].append(di("dims", dims))
        cols["v"].append(v)
        cols["lo"].append(_num(r.get("value_min")))
        cols["hi"].append(_num(r.get("value_max")))
        k = r.get("kind") or ""
        c = r.get("confidence") or ""
        cols["k"].append(KINDS.index(k) if k in KINDS else None)
        cols["c"].append(CONFS.index(c) if c in CONFS else None)
        cols["s"].append([di("source", s) for s in (r.get("source_id") or "").split(";") if s])
        cols["m"].append(di("method", r["method_id"]) if r.get("method_id") else None)
        cols["pg"].append(r.get("source_page") or "")
        cols["n"].append(r.get("notes") or "")
        b = bucket(per, pt)
        cols["b"].append(b)
        if b and v is not None:
            periods_seen.add(b)
            if per == b:
                periods_seen.add(per)
    dicts["unit"] = sorted({c["unit"] for c in catalog})
    dicts["kind"] = KINDS
    dicts["confidence"] = CONFS
    dicts["indicator"] = [c["id"] for c in catalog]

    # выбираемые периоды: годы строго до года среза и кварталы до периода сборки
    py = period_key(period)
    periods = sorted({p for p in periods_seen | {period}
                      if period_key(p) <= py and (_Q.match(p) or (_Y.match(p) and int(p) < py[0]))}, key=period_key)
    # кварталы-«корзины» старых точечных значений (2022Q4 из «2022») в выбор периода не попадают:
    # ряд начинается с первого квартала, заданного в данных явно
    explicit_q = sorted(period_key(per) for _, _, _, per, _ in items if _Q.match(per))
    if explicit_q:
        periods = [p for p in periods if not _Q.match(p) or period_key(p) >= explicit_q[0]]

    regions = [{"code": r["geo_code"], "name": r.get("name_short") or r["name_ru"], "fd": r["fd_code"],
                "pop": _num(r.get("population_2026")) or _num(r.get("population_2025")),
                "on_map": int(r.get("on_map") or 0)} for r in ds["regions"]]
    cities = [{"code": c["geo_code"], "name": c["name_ru"], "region": c["region_code"],
               "lat": _num(c.get("lat")), "lon": _num(c.get("lon")),
               "pop": _num(c.get("population_2026")) or _num(c.get("population_2025")),
               "group": c.get("pop_group"), "federal": int(c.get("is_federal_city") or 0)} for c in ds["cities"]]

    methodology = []
    for mid, text in ds["methodology"]:
        title, html = render_markdown(text)
        methodology.append({"id": mid, "title": title or mid, "html": html})

    libs = []
    mf = root / "vendor" / "manifest.json"
    if mf.is_file():
        libs = [{k: l.get(k) for k in ("name", "version", "license", "source_url")}
                for l in json.loads(mf.read_text(encoding="utf-8"))]
    err_path = root / "ERRATA.md"
    errata = parse_errata(err_path.read_text(encoding="utf-8")) if err_path.is_file() else []

    sources = [{"id": s["source_id"], "org": s.get("org", ""), "title": s.get("title", ""), "url": s.get("url", ""),
                "published": s.get("published", ""), "checked": s.get("checked", ""),
                "primary": s.get("primary", ""), "access": s.get("access", "")} for s in ds["sources"]]
    unknown = sorted(set(dicts["source"]) - src_ids)

    indicators = [{"id": c["id"], "name_ru": c["name_ru"], "definition": c.get("definition", ""), "unit": c["unit"],
                   "block": c["block"], "section": c["section"], "period_type": c["period_type"],
                   "periodicity": c.get("periodicity", []), "geo_levels": c.get("geo_levels", []), "dims": c.get("dims", []),
                   "additive": bool(c.get("additive")), "bounds": c.get("bounds"),
                   "scenario_order": c.get("scenario_order"), "kpi": bool(c.get("kpi")), "map": bool(c.get("map")),
                   "priority": c.get("priority", "extended")} for c in catalog]

    payload = {
        "meta": {"atlas_version": period, "built_at": built_at, "git_commit": git_commit,
                 "default_period": period, "periods": periods,
                 "data_as_of": data_as_of or ds.get("data_as_of") or built_at[:10],
                 "synthetic": bool(ds["synthetic"]), "map_stub": bool(ds.get("map_stub")),
                 "unknown_sources": unknown},
        "dict": dicts,
        "rows": cols,
        "indicators": indicators,
        "geo": {"fd": [{"code": f["geo_code"], "name": f["name_ru"]} for f in ds["federal_districts"]],
                "regions": regions, "cities": cities},
        "reference": {
            "vehicles": [{"id": v["model_id"], "make": v["make_id"], "make_name": v.get("make_name", ""),
                          "name": v.get("model_name", ""), "cls": v.get("vehicle_class", ""),
                          "pt": v.get("powertrain", ""), "loc": v.get("localization_status", "")}
                         for v in ds["vehicles"]],
            "aggregators": [{"id": a["aggregator_id"], "name": a.get("name_ru") or a["aggregator_id"]}
                            for a in ds["aggregators"]]},
        "sources": sources,
        "regulations": ds["regulations"],
        "methodology": methodology,
        "errata": errata,
        "libs": libs,
    }
    return payload
