# Taxi Market Russia

Независимый долгосрочный аналитический проект: доказательный атлас рынка такси Российской Федерации с ежеквартальным обновлением.

**Статус:** реализованы фазы Ф0–Ф5 PLAN.md, выпуск [atlas/atlas-2026Q3.html](atlas/atlas-2026Q3.html) (2026-12-17). Итоги и что дальше — [STATUS.md](STATUS.md).

- Отчёт R0: [research/R0/R0_REPORT.md](research/R0/R0_REPORT.md)
- Показатели R0: [data/national/indicators_R0.csv](data/national/indicators_R0.csv)
- Города 300k+: [data/reference/cities_300k_R0.csv](data/reference/cities_300k_R0.csv)
- Карта источников: [sources/source_map_R0.csv](sources/source_map_R0.csv)

Правила данных: каждое число имеет ссылку, документ, страницу/таблицу, период, географию, единицу, определение, даты публикации и проверки, тип (факт/расчёт/оценка/гипотеза) и уровень достоверности. Отсутствие данных ≠ ноль. Записи реестров ≠ уникальные автомобили ≠ работающие на линии.

## Как собрать атлас

Атлас v1 — файл `atlas/atlas-2026Q3.html` (офлайн, одна страница). Контракты реализации: [CONTRACTS.md](CONTRACTS.md).

```bash
uv sync
uv run python -m pipeline validate
uv run python -m pipeline publish
uv run python -m pipeline build --period 2026Q3 --out atlas/atlas-2026Q3.html
python3 tests/check_repo.py
uv run pytest
```
