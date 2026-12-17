"""publish: validate → склейка staging → data/published/* (детерминированно, §10.2)."""
from __future__ import annotations

from pathlib import Path

from pipeline import catalog as catalog_mod, io, registry, schema as S, validate


def build_outputs(root: Path, catalog: dict) -> dict[str, bytes]:
    """Содержимое data/published/* (путь относительно корня → байты). Не пишет на диск."""
    root = Path(root)
    rows: list[dict] = []
    for p in validate.staging_files(root):
        header, rs = io.read_csv(p)
        rows += rs
    rows.sort(key=lambda r: (r["indicator_id"], r["geo_code"], r["period"], r["dims"]))

    reg_rows: list[dict] = []
    reg_path = root / S.STAGING_DIR / S.REGULATIONS_STAGING
    if reg_path.is_file():
        reg_rows = io.read_csv(reg_path)[1]
    reg_rows.sort(key=lambda r: (r["norm_id"], r["geo_code"]))

    pub = f"{S.PUBLISHED_DIR}/"
    return {
        pub + "indicators.csv": io.csv_bytes(S.INDICATOR_COLUMNS, rows),
        pub + "regulations.csv": io.csv_bytes(S.REGULATION_COLUMNS, reg_rows),
        pub + "sources.csv": io.csv_bytes(S.SOURCE_COLUMNS, registry.merged_rows(root)),
        pub + "catalog.json": catalog_mod.to_json_bytes(catalog),
    }


def run(args) -> int:
    root = Path(args.root)
    catalog = catalog_mod.load_yaml(root)
    errors, warnings = validate.run_all(root, catalog, check_published=False)  # published — результат, не вход
    for w in warnings:
        print(f"Предупреждение: {w}")
    if errors:
        print(f"publish остановлен: найдено ошибок {len(errors)}")
        print("\n".join(errors))
        return 1
    outputs = build_outputs(root, catalog)
    changed = []
    for rel, data in outputs.items():
        p = root / rel
        if not p.is_file() or p.read_bytes() != data:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            changed.append(rel)
    n_rows = outputs[f"{S.PUBLISHED_DIR}/indicators.csv"].count(b"\n") - 1
    print(f"publish: строк показателей {n_rows}; "
          + (f"обновлено файлов: {len(changed)} ({', '.join(changed)})" if changed else "файлы не изменились"))
    return 0
