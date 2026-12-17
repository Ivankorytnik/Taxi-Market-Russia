"""snapshot YYYYQn: неизменяемая копия published + reference + каталог + методики (§10.2)."""
from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

from pipeline import io, registry, schema as S


SOURCES = [S.PUBLISHED_DIR, S.REFERENCE_DIR, S.CATALOG_YAML, S.METHODOLOGY_DIR]


def collect(root: Path) -> list[tuple[Path, str]]:
    """(исходный файл, путь внутри снимка) — в детерминированном порядке."""
    out = []
    for item in SOURCES:
        p = root / item
        if p.is_file():
            out.append((p, item))
        elif p.is_dir():
            for f in sorted(x for x in p.rglob("*") if x.is_file()):
                out.append((f, str(f.relative_to(root))))
    return sorted(out, key=lambda t: t[1])


def run(args) -> int:
    root = Path(args.root)
    period = args.period
    if not S.RE_SNAPSHOT.match(period):
        print(f"snapshot: период «{period}» не вида YYYYQn")
        return 1
    dest = root / S.SNAPSHOTS_DIR / period
    if dest.exists():
        print(f"snapshot: каталог {dest.relative_to(root)} уже существует — снимки неизменяемы, отказ")
        return 1
    files = collect(root)
    manifest_files = []
    for src, rel in files:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
        manifest_files.append({"path": rel, "sha256": registry.sha256_file(target), "bytes": target.stat().st_size})
    manifest = {"snapshot": period, "created": date.today().isoformat(), "files": manifest_files}
    (dest / "MANIFEST.json").write_bytes(io.json_bytes(manifest))
    print(f"snapshot: {period}: {len(manifest_files)} файлов → {dest.relative_to(root)}")
    return 0
