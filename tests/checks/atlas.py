"""Проверки атласа A1, A2, V1 (CONTRACTS.md §12). Только стандартная библиотека.

Подхватывается tests/check_repo.py (Ф0) через функцию run(root) -> (ошибки, предупреждения).
Проверки A1 «нет внешних ресурсов, fetch, XMLHttpRequest, import(» применяются к собственному коду и разметке атласа.
Сторонние библиотеки в HTML лежат в блоках <script data-vendor=...> / <style data-vendor=...>: они закреплены по
sha256 проверкой V1 (Tabulator содержит модуль ajax со словами fetch/XMLHttpRequest, который в атласе не используется);
отсутствие сетевых запросов подтверждает A3 (tests/test_build.py).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

MAX_BYTES = 8 * 1024 * 1024
VENDOR_BLOCK = re.compile(r"<(script|style)\b[^>]*\bdata-vendor=[^>]*>.*?</\1>", re.S)
JSON_BLOCK = re.compile(r'<script\b[^>]*type="application/json"[^>]*>.*?</script>', re.S)
SCRIPT_SRC = re.compile(r"<script\b[^>]*\bsrc\s*=", re.I)
LINK_HREF = re.compile(r"<link\b[^>]*\bhref\s*=", re.I)
EXTERNAL_RES = re.compile(r"""(<(?:img|iframe|source|audio|video|embed)\b[^>]*\bsrc\s*=\s*["']?https?:)|(url\(\s*["']?https?:)|(@import)""", re.I)
FORBIDDEN_CODE = ["fetch(", "XMLHttpRequest", "import(", "navigator.sendBeacon", "new WebSocket", "new EventSource"]


def atlas_files(root: Path) -> list[Path]:
    d = root / "atlas"
    return sorted(d.glob("*.html")) if d.is_dir() else []


def check_a1(path: Path, rel: str, errors: list[str]) -> None:
    size = path.stat().st_size
    if size > MAX_BYTES:
        errors.append(f"[A1] {rel}: {size} байт больше 8 МБ")
    html = path.read_text(encoding="utf-8")
    if SCRIPT_SRC.search(html):
        errors.append(f"[A1] {rel}: найден <script src=…>")
    if LINK_HREF.search(html):
        errors.append(f"[A1] {rel}: найден <link href=…>")
    own = JSON_BLOCK.sub("", VENDOR_BLOCK.sub("", html))
    for tok in FORBIDDEN_CODE:
        if tok in own:
            errors.append(f"[A1] {rel}: в собственном коде найдено «{tok}»")
    if EXTERNAL_RES.search(own):
        errors.append(f"[A1] {rel}: внешний ресурс (img/iframe/url()/@import по http)")
    for m in re.finditer(r'<script\b([^>]*)>', html):
        attrs = m.group(1)
        if "src" in attrs.lower() and "data-vendor" not in attrs:
            errors.append(f"[A1] {rel}: подозрительный <script {attrs.strip()}>")


def check_a2(path: Path, rel: str, errors: list[str]) -> None:
    html = path.read_text(encoding="utf-8")
    for needle, what in [("openstreetmap.org/copyright", "ссылка OSM"), ("ODbL", "лицензия ODbL"),
                         ("участники", "атрибуция «© участники OpenStreetMap»"), ("Нет на карте", "подпись о субъектах без границ")]:
        if needle not in html:
            errors.append(f"[A2] {rel}: нет {what} («{needle}»)")


def check_v1(root: Path, errors: list[str]) -> None:
    mf = root / "vendor" / "manifest.json"
    if not mf.is_file():
        errors.append("[V1] нет vendor/manifest.json")
        return
    libs = json.loads(mf.read_text(encoding="utf-8"))
    if not isinstance(libs, list) or not libs:
        errors.append("[V1] vendor/manifest.json пуст")
        return
    for lib in libs:
        for k in ("name", "version", "license", "source_url", "files"):
            if k not in lib:
                errors.append(f"[V1] manifest: у {lib.get('name', '?')} нет поля {k}")
        dirs = set()
        for f in lib.get("files", []):
            p = root / "vendor" / f["path"]
            dirs.add(p.parent)
            if not p.is_file():
                errors.append(f"[V1] нет файла vendor/{f['path']}")
                continue
            if hashlib.sha256(p.read_bytes()).hexdigest() != f["sha256"]:
                errors.append(f"[V1] sha256 vendor/{f['path']} не совпадает с manifest.json")
        for d in dirs:
            if not (d / "LICENSE").is_file():
                errors.append(f"[V1] рядом с {d.relative_to(root)} нет LICENSE")


def run(root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    root = Path(root)
    if (root / "vendor").is_dir():
        check_v1(root, errors)
    files = atlas_files(root)
    if not files:
        warnings.append("[A1/A2] нет atlas/*.html (atlas-preview.html в .gitignore; соберите его для проверки)")
    for p in files:
        rel = str(p.relative_to(root))
        check_a1(p, rel, errors)
        check_a2(p, rel, errors)
    return errors, warnings


if __name__ == "__main__":
    import sys
    e, w = run(Path(__file__).resolve().parent.parent.parent)
    for x in w:
        print("предупреждение:", x)
    for x in e:
        print("ОШИБКА:", x)
    sys.exit(1 if e else 0)
