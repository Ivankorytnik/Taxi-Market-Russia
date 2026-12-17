"""Чтение и запись CSV/YAML/JSON. CSV пишется только модулем csv (правило Л1): UTF-8, LF."""
from __future__ import annotations

import csv
import json
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    """Возвращает (заголовок, строки-словари). Строка с неверным числом столбцов не скрывается:
    лишние поля попадают под ключ None, недостающие — в None (ловит validate)."""
    with Path(path).open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, [])
        rows = []
        for r in reader:
            if not r:
                continue
            rows.append(dict(zip(header, r)) if len(r) == len(header) else _ragged(header, r))
    return header, rows


def _ragged(header: list[str], r: list[str]) -> dict:
    d = dict(zip(header, r))
    d["__ragged__"] = len(r)
    return d


def write_csv(path: Path, header: list[str], rows: list[dict[str, str]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow([r.get(c, "") for c in header])


def csv_bytes(header: list[str], rows: list[dict[str, str]]) -> bytes:
    import io as _io
    buf = _io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    for r in rows:
        w.writerow([r.get(c, "") for c in header])
    return buf.getvalue().encode("utf-8")


def read_yaml(path: Path):
    import yaml  # ленивый импорт: нужен только конвейеру, не tests/check_repo.py
    with Path(path).open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_json(path: Path):
    with Path(path).open(encoding="utf-8") as f:
        return json.load(f)


def json_bytes(obj) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
