#!/usr/bin/env python3
"""Автоматические проверки репозитория Taxi Market Russia.

Запуск из корня репозитория:  python3 tests/check_repo.py
Только стандартная библиотека Python 3. Код возврата 0 — всё в порядке, 1 — есть ошибки.
Каждая проверка ссылается на правило из AGENTS.md (раздел «Правила из исправлений» или «Правила данных»).
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


# П1. Обязательные файлы на месте.
REQUIRED = ["AGENTS.md", "CLAUDE.md", "README.md", "VISION.md", "ARCHITECTURE.md",
            "DECISIONS.md", "STATE.md", "ROADMAP.md", "ERRATA.md", "STATUS.md"]
for name in REQUIRED:
    if not (ROOT / name).is_file():
        err(f"[П1] нет обязательного файла {name}")

# Л1. В каждом CSV у всех строк одинаковое число столбцов (ошибка R0, см. ERRATA).
for path in sorted(ROOT.rglob("*.csv")):
    if ".git" in path.parts:
        continue
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        err(f"[Л1] пустой CSV {path.relative_to(ROOT)}")
        continue
    n = len(rows[0])
    for i, r in enumerate(rows[1:], start=2):
        if len(r) != n:
            err(f"[Л1] {path.relative_to(ROOT)}: строка {i} содержит {len(r)} столбцов вместо {n}")

# Д1–Д4. Реестр показателей: обязательные поля, допустимые типы, даты, ссылки.
DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
TYPES = {"факт", "расчёт", "оценка", "гипотеза"}
CONF = {"высокая", "средняя", "низкая"}
for path in sorted((ROOT / "data").rglob("indicators*.csv")):
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rel = path.relative_to(ROOT)
        need = ["id", "indicator", "unit", "period", "geography", "url", "checked", "type", "confidence"]
        missing_cols = [c for c in need if c not in (reader.fieldnames or [])]
        if missing_cols:
            err(f"[Д1] {rel}: нет столбцов {missing_cols}")
            continue
        seen = set()
        for i, r in enumerate(reader, start=2):
            for c in need:
                if not (r.get(c) or "").strip():
                    err(f"[Д1] {rel}: строка {i} ({r.get('id')}): пустое поле {c}")
            if r["id"] in seen:
                err(f"[Д1] {rel}: повтор id {r['id']}")
            seen.add(r["id"])
            if r["type"] not in TYPES:
                err(f"[Д2] {rel}: {r['id']}: тип «{r['type']}» не из {sorted(TYPES)}")
            if r["confidence"] not in CONF:
                err(f"[Д2] {rel}: {r['id']}: достоверность «{r['confidence']}» не из {sorted(CONF)}")
            for c in ("checked", "published"):
                v = (r.get(c) or "").strip()
                if v and not DATE.match(v):
                    err(f"[Д3] {rel}: {r['id']}: дата {c}=«{v}» не в формате ГГГГ[-ММ[-ДД]]")
            if not r["url"].startswith(("http://", "https://")):
                err(f"[Д4] {rel}: {r['id']}: url не является ссылкой")
            # Д5. «Нет данных» не записывается нулём.
            if r.get("value", "").strip() in {"0", "0.0"} and "ноль подтверждён" not in r.get("notes", ""):
                err(f"[Д5] {rel}: {r['id']}: значение 0 без пометки «ноль подтверждён» в notes")

# Д6. Справочник городов: население числом, группа соответствует населению, порог 300 тыс.
cities = ROOT / "data" / "reference" / "cities_300k_R0.csv"
if cities.is_file():
    def group(p: int) -> str:
        return "1000+" if p >= 1000 else "500-999" if p >= 500 else "400-499" if p >= 400 else "300-399"
    with cities.open(encoding="utf-8", newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            try:
                p = int(r["pop_2025_thousand"])
            except ValueError:
                err(f"[Д6] cities: строка {i}: население не число")
                continue
            if p < 300:
                err(f"[Д6] cities: {r['city']} {p} тыс. ниже порога 300")
            if r["group"] != group(p):
                err(f"[Д6] cities: {r['city']} группа {r['group']} не соответствует {p} тыс.")

# С1. STATUS.md: последняя запись начинается с «Задача завершена.» / «Задача не завершена.»,
# содержит обязательные пункты, а незавершённая задача — пункт «Продолжить с».
status = ROOT / "STATUS.md"
if status.is_file():
    text = status.read_text(encoding="utf-8")
    parts = re.split(r"^## ", text, flags=re.M)
    if len(parts) < 2:
        err("[С1] STATUS.md: нет ни одной записи вида «## ГГГГ-ММ-ДД — тема»")
    else:
        entry = parts[1]
        lines = [l.strip() for l in entry.splitlines()[1:] if l.strip()]
        first = lines[0] if lines else ""
        if first not in ("Задача завершена.", "Задача не завершена."):
            err(f"[С1] STATUS.md: первая строка записи «{first}» вместо «Задача завершена.» / «Задача не завершена.»")
        for key in ("Как было:", "Как стало:", "Почему:", "Проверено:", "Выложено:", "Нужно от владельца:"):
            if key not in entry:
                err(f"[С1] STATUS.md: в последней записи нет пункта «{key}»")
        if first == "Задача не завершена." and "Продолжить с:" not in entry:
            err("[С1] STATUS.md: задача не завершена, но нет пункта «Продолжить с:»")

if errors:
    print(f"Найдено ошибок: {len(errors)}")
    print("\n".join(errors))
    sys.exit(1)
print("Все проверки пройдены.")
