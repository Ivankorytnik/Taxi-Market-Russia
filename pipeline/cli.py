"""Командная строка конвейера: `python -m pipeline <команда>` (CONTRACTS.md §10.2).

Подкоманды вызывают `pipeline.<модуль>.run(args)` с ленивым импортом, чтобы задачи Ф3/Ф4 не правили cli.py.
"""
from __future__ import annotations

import argparse
import importlib
import sys

from pipeline import io

# команда → (модуль, кто владелец, если модуля ещё нет)
COMMANDS = {
    "validate": "pipeline.validate",
    "publish": "pipeline.publish",
    "coverage": "pipeline.coverage",
    "snapshot": "pipeline.snapshot",
    "build": "pipeline.build",
}
MODELS = {"market": "3a", "tco": "3b", "forecast": "3c"}
OWNERS = {"pipeline.build": "Ф4", "pipeline.models.market": "3a", "pipeline.models.tco": "3b",
          "pipeline.models.forecast": "3c"}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pipeline", description="Конвейер данных атласа рынка такси РФ")
    p.add_argument("--root", default=str(io.repo_root()), help="корень репозитория (по умолчанию — этот)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="проверить каталог, реестр, справочники, staging и published")
    sub.add_parser("publish", help="validate → склейка staging → data/published/*")
    c = sub.add_parser("coverage", help="таблица покрытия показатель × территория × квартал")
    c.add_argument("--period", required=True, help="квартал или год, например 2026Q3")
    c.add_argument("--out", help="файл отчёта (по умолчанию — в stdout)")
    s = sub.add_parser("snapshot", help="неизменяемый снимок snapshots/YYYYQn/")
    s.add_argument("period", help="квартал выпуска, например 2026Q3")
    m = sub.add_parser("model", help="пересчёт модели (Ф3)")
    m.add_argument("name", choices=sorted(MODELS), help="модель")
    b = sub.add_parser("build", help="сборка атласа (Ф4)")
    b.add_argument("--period", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--synthetic", action="store_true", help="синтетические данные (только для atlas-preview.html)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    modname = f"pipeline.models.{args.name}" if args.command == "model" else COMMANDS[args.command]
    try:
        module = importlib.import_module(modname)
    except ModuleNotFoundError as e:
        if e.name == modname:
            owner = OWNERS.get(modname, "?")
            print(f"Ошибка: модуль {modname} ещё не реализован (задача {owner}, CONTRACTS.md §14.2). "
                  f"Команда «{args.command}» пока недоступна.", file=sys.stderr)
            return 2
        raise
    return int(module.run(args) or 0)
