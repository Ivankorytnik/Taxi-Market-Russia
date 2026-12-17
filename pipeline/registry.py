"""Реестр источников sources/registry/*.csv (§7): чтение, проверки R1–R3, склейка."""
from __future__ import annotations

import hashlib
from pathlib import Path

from pipeline import io, schema as S


def registry_files(root: Path) -> list[Path]:
    d = Path(root) / S.REGISTRY_DIR
    return sorted(d.glob("*.csv")) if d.is_dir() else []


def load(root: Path) -> list[tuple[Path, list[str], list[dict]]]:
    return [(p, *io.read_csv(p)) for p in registry_files(root)]


def source_ids(root: Path) -> set[str]:
    out: set[str] = set()
    for _, _, rows in load(root):
        out.update(r.get("source_id", "") for r in rows)
    return out


def merged_rows(root: Path) -> list[dict]:
    rows = [r for _, _, rs in load(root) for r in rs]
    return sorted(rows, key=lambda r: r["source_id"])


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check(root: Path) -> tuple[list[str], list[str]]:
    """R1 (формат), R2 (дубли URL — предупреждение), R3 (снимки и sha256)."""
    root = Path(root)
    errors: list[str] = []
    warnings: list[str] = []
    seen_ids: dict[str, str] = {}
    seen_urls: dict[str, str] = {}
    for path, header, rows in load(root):
        rel = path.relative_to(root)
        if header != S.SOURCE_COLUMNS:
            errors.append(f"[R1] {rel}: столбцы {header} вместо {S.SOURCE_COLUMNS}")
            continue
        prefix = path.stem
        for n, r in enumerate(rows, start=2):
            where = f"{rel}:{n}"
            if "__ragged__" in r:
                errors.append(f"[R1] {where}: неверное число столбцов ({r['__ragged__']})")
                continue
            sid = r["source_id"]
            if not S.RE_SOURCE_ID.match(sid):
                errors.append(f"[R1] {where}: source_id «{sid}» не по шаблону <префикс>.<слаг>")
            elif sid.split(".")[0] != prefix:
                errors.append(f"[R1] {where}: префикс source_id «{sid}» не равен имени файла «{prefix}»")
            if sid in seen_ids:
                errors.append(f"[R1] {where}: source_id «{sid}» уже есть в {seen_ids[sid]}")
            seen_ids.setdefault(sid, where)
            url = r["url"]
            if not S.RE_URL.match(url):
                errors.append(f"[R1] {where}: {sid}: url «{url}» не http(s)://")
            elif url in seen_urls and seen_urls[url] != sid:
                warnings.append(f"[R2] {where}: {sid}: тот же URL, что у {seen_urls[url]}")
            else:
                seen_urls.setdefault(url, sid)
            for col in ("org", "title"):
                if not r[col].strip():
                    errors.append(f"[R1] {where}: {sid}: пустое поле {col}")
            if r["published"] and not S.RE_DATE_LOOSE.match(r["published"]):
                errors.append(f"[R1] {where}: {sid}: published «{r['published']}» не ГГГГ[-ММ[-ДД]]")
            if not S.valid_date(r["checked"]):
                errors.append(f"[R1] {where}: {sid}: checked «{r['checked']}» не ГГГГ-ММ-ДД")
            for col, allowed in (("doc_type", S.SOURCE_DOC_TYPES), ("access", S.SOURCE_ACCESS),
                                 ("primary", S.SOURCE_PRIMARY)):
                if r[col] not in allowed:
                    errors.append(f"[R1] {where}: {sid}: {col} «{r[col]}» не из {allowed}")
            if r["archive_url"] and not S.RE_URL.match(r["archive_url"]):
                errors.append(f"[R1] {where}: {sid}: archive_url не http(s)://")
            if r["raw_path"] or r["sha256"]:
                errors.extend(_check_raw(root, where, sid, r))
    return errors, warnings


def _check_raw(root: Path, where: str, sid: str, r: dict) -> list[str]:
    out = []
    if not r["raw_path"] or not r["sha256"]:
        return [f"[R3] {where}: {sid}: raw_path и sha256 заполняются вместе"]
    p = root / r["raw_path"]
    if not p.is_file():
        return [f"[R3] {where}: {sid}: нет файла {r['raw_path']}"]
    actual = sha256_file(p)
    if actual != r["sha256"]:
        out.append(f"[R3] {where}: {sid}: sha256 в реестре не совпадает с файлом {r['raw_path']}")
    sums = p.parent / "SHA256SUMS"
    if not sums.is_file():
        out.append(f"[R3] {where}: {sid}: нет {sums.relative_to(root)}")
    else:
        listed = {}
        for line in sums.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) == 2:
                listed[parts[1].lstrip("*")] = parts[0]
        if listed.get(p.name) != actual:
            out.append(f"[R3] {where}: {sid}: SHA256SUMS не содержит верный хеш для {p.name}")
    return out
