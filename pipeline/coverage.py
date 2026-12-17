"""coverage: таблица «показатель × территория × квартал: есть / нет данных» (§10.2)."""
from __future__ import annotations

from pathlib import Path

from pipeline import catalog as catalog_mod, io, schema as S, validate

HAS, NONE, NA, EXPL = "есть", "нет данных", "н/п", "нет данных*"


def periods_for(period: str) -> list[str]:
    """Колонки: год 2025 и кварталы 2025Q1 … period (для квартала); для года — годы 2025 … period."""
    if S.RE_YEAR.match(period):
        return [str(y) for y in range(2025, int(period) + 1)]
    m = S.RE_QUARTER.match(period)
    if not m:
        raise ValueError(f"период «{period}» не вида YYYY или YYYYQn")
    y, q = int(m[1]), int(m[2])
    cols = ["2025"] if y >= 2025 else []
    for yy in range(2025, y + 1):
        for qq in range(1, 5):
            if (yy, qq) <= (y, q):
                cols.append(f"{yy}Q{qq}")
    return cols


def _in_period(row_period: str, ptype: str, col: str) -> bool:
    """Попадает ли строка в столбец col по правилам §3 (interval — точное совпадение; point — дата внутри)."""
    if ptype == "interval":
        return row_period == col
    k = S.period_kind(row_period)
    if k is None:
        return False
    if S.RE_YEAR.match(col):
        return k == "year" and row_period == col or k in ("month", "date") and row_period[:4] == col
    return S.quarter_bucket(row_period) == col and k != "year"


def compute(root: Path, catalog: dict, period: str):
    cols = periods_for(period)
    cat = catalog["indicators"]
    rows = []
    pub = root / S.PUBLISHED_DIR / "indicators.csv"
    if pub.is_file():
        rows = io.read_csv(pub)[1]
    by_ind: dict[str, list[dict]] = {}
    for r in rows:
        by_ind.setdefault(r["indicator_id"], []).append(r)
    out = []
    for ind in cat:
        rs = by_ind.get(ind["id"], [])
        main = "RU" if "country" in ind["geo_levels"] else "WORLD" if "world" in ind["geo_levels"] else None
        cells = []
        for c in cols:
            if main is None:
                cells.append(NA)
                continue
            hit = [r for r in rs if r["geo_code"] == main and _in_period(r["period"], ind["period_type"], c)]
            if any(r["value"] != "" for r in hit):
                cells.append(HAS)
            elif hit:
                cells.append(EXPL)
            else:
                cells.append(NONE)
        last = cols[-1]
        reg_n = len({r["geo_code"] for r in rs if S.RE_GEO_REGION.match(r["geo_code"]) and r["value"] != ""
                     and _in_period(r["period"], ind["period_type"], last)})
        city_n = len({r["geo_code"] for r in rs if S.RE_GEO_CITY.match(r["geo_code"]) and r["value"] != ""
                      and _in_period(r["period"], ind["period_type"], last)})
        out.append((ind, main, cells, reg_n, city_n))
    return cols, out


def render(catalog: dict, cols: list[str], data) -> str:
    lines = [f"# Покрытие данных на {cols[-1]}", "",
             "Сформировано командой `pipeline coverage` из `data/published/indicators.csv`. "
             "«есть» — значение найдено по правилам CONTRACTS.md §3; «нет данных*» — явная строка «нет данных:» с причиной; "
             "«н/п» — у показателя нет уровня РФ/мир. Регионы и города — число территорий со значением в последнем столбце.", ""]
    total = {"core": [0, 0], "extended": [0, 0]}
    for ind, main, cells, _, _ in data:
        total[ind["priority"]][0] += 1
        if cells and cells[-1] == HAS:
            total[ind["priority"]][1] += 1
    lines.append(f"Показателей `core`: {total['core'][0]}, из них с данными по РФ/миру за {cols[-1]}: {total['core'][1]}. "
                 f"`extended`: {total['extended'][0]}, с данными: {total['extended'][1]}.")
    lines.append("")
    for block, meta in catalog["blocks"].items():
        lines += [f"## {block} — {meta['name_ru']}", "",
                  "| Показатель | Приоритет | Территория | " + " | ".join(cols) + f" | Регионов {cols[-1]} | Городов {cols[-1]} |",
                  "|---|---|---|" + "---|" * len(cols) + "---|---|"]
        for ind, main, cells, reg_n, city_n in data:
            if ind["block"] != block:
                continue
            lines.append(f"| `{ind['id']}` | {ind['priority']} | {main or '—'} | " + " | ".join(cells)
                         + f" | {reg_n} | {city_n} |")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def run(args) -> int:
    root = Path(args.root)
    catalog = catalog_mod.load_yaml(root)
    try:
        cols, data = compute(root, catalog, args.period)
    except ValueError as e:
        print(f"coverage: {e}")
        return 1
    text = render(catalog, cols, data)
    if args.out:
        out = root / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"coverage: записано {args.out}")
    else:
        print(text, end="")
    return 0
