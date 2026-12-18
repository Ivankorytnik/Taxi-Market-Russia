# CONTRACTS — контракты реализации атласа v1

Статус: **принято** 2026-12-17 (архитектор, по поручению владельца выполнить PLAN.md). Этот файл — инструкция для исполнителей задач PLAN.md. Он уточняет ARCHITECTURE.md и не меняет VISION.md. При конфликте: владелец → AGENTS.md → этот файл → ARCHITECTURE.md → PLAN.md.

Правила чтения:
- «ДОЛЖЕН / НЕЛЬЗЯ» — обязательно. Если контракт не покрывает случай — не придумывайте, запишите вопрос в свой отчёт задачи (§14.4) и сделайте самый консервативный вариант («нет данных», `extended`, без нового id).
- Изменить контракт может только интегратор (запись в DECISIONS.md).
- Уточнения интегратора 2026-12-17: `calc.external-estimate` (§13.1); `month` для `point` (§3); `prt.aggregator_presence` допускает уровень `region` для городов федерального значения.

---

## 1. Раскладка каталогов

```
CONTRACTS.md                       этот файл
pyproject.toml, uv.lock            окружение (Ф0; меняет только интегратор)
.github/workflows/checks.yml       проверки на push/PR (Ф0)
.github/workflows/release.yml      сборка по тегу vYYYYQn (Ф5)
data/
  indicators.yml                   каталог показателей (§5) — источник истины для indicator_id
  datapackage.json                 Frictionless-описание published/ и reference/ (§9)
  reference/                       справочники (§8): federal_districts.csv, regions.csv, cities.csv,
                                   vehicles.csv, aggregators.csv; cities_300k_R0.csv — архив R0, не править
  national/indicators_R0.csv       архив R0, не править (источник миграции Ф0)
  staging/<файл>.csv               рабочий слой: один файл на задачу (§14), схема = §2
  staging/regulations.csv          нормы (§6), владелец 2f
  models/                          входные параметры моделей Ф3: scenarios.yml, tco.yml (§13)
  published/                       ГЕНЕРИРУЕТСЯ `pipeline publish`, руками не править:
    indicators.csv                 все показатели (схема §2)
    regulations.csv                нормы (§6)
    sources.csv                    склейка sources/registry/*.csv (§7)
    catalog.json                   indicators.yml в JSON (для проверок на stdlib)
sources/
  source_map_R0.csv                архив R0 (карта типов источников), не править
  registry/<префикс>.csv           реестр документов-источников, один файл на задачу (§7)
  raw/<source_id>/                 снимки документов + SHA256SUMS (§7.3)
maps/
  regions.topo.json                85 субъектов, TopoJSON (1e)
  build_map.sh, README.md          воспроизводимая сборка карты и атрибуция ODbL (1e)
  preview.png                      предпросмотр (1e)
pipeline/                          Python-пакет конвейера (§10)
templates/                         Jinja2-шаблон, JS и CSS атласа (Ф4)
vendor/                            JS-библиотеки с версиями и лицензиями (§10.4)
atlas/atlas-YYYYQn.html            собранные выпуски (только Ф5/Ф6); atlas-preview.html — в .gitignore
methodology/*.md                   методики (§13)
snapshots/YYYYQn/                  замороженная копия published + reference + catalog (Ф5)
research/                          отчёты задач, покрытие, аудит (§14.4)
tests/check_repo.py                стандартные проверки (stdlib), запускает tests/checks/*.py
tests/checks/<модуль>.py           проверки задач (stdlib), подхватываются автоматически
tests/test_*.py                    pytest для конвейера
```

Все CSV: UTF-8 без BOM, разделитель `,`, кавычки `"` по необходимости, перевод строки LF, первая строка — заголовок. Писать только модулем `csv` (правило Л1). Числа: точка как десятичный разделитель, без разделителей тысяч, без экспоненты, без `%` и единиц в ячейке.

---

## 2. Длинный CSV показателей

Одна строка = одно значение одного показателя за один период по одной территории и одному набору разрезов. Схема одинакова для `data/staging/*.csv` (кроме `regulations.csv`) и `data/published/indicators.csv`. Порядок столбцов строго такой:

| # | Столбец | Тип | Обязателен | Правило |
|---|---|---|---|---|
| 1 | `indicator_id` | строка | да | есть в `data/indicators.yml` |
| 2 | `period` | строка | да | формат §3; гранулярность разрешена в `periodicity` показателя |
| 3 | `geo_code` | строка | да | код §4; уровень разрешён в `geo_levels` показателя |
| 4 | `dims` | строка | нет | разрезы `ключ=значение;ключ=значение`, ключи по алфавиту, только ключи из `dims` показателя, значения по §4.3; пусто = итог без разреза |
| 5 | `value` | число | да* | *пусто только в строке «нет данных» |
| 6 | `value_min` | число | для оценок | нижняя граница диапазона |
| 7 | `value_max` | число | для оценок | верхняя граница диапазона |
| 8 | `unit` | строка | да | дословно `unit` из каталога; значение переводится в единицу каталога (тыс. → шт. и т.п.) |
| 9 | `kind` | enum | да* | `факт` / `расчёт` / `оценка` / `гипотеза`, из `allowed_kinds`; *пусто в строке «нет данных» |
| 10 | `confidence` | enum | да* | `высокая` / `средняя` / `низкая`; *пусто в строке «нет данных» |
| 11 | `method_id` | строка | для `расчёт`, `оценка` | `<файл>.<метод>`, метод описан в `methodology/<файл>.md` (§13) |
| 12 | `source_id` | строка | да* | один или несколько id из реестра через `;`; *в строке «нет данных» — источник, где искали, если был |
| 13 | `source_page` | строка | для `факт` | страница, таблица, раздел или «текст» |
| 14 | `as_of` | дата | да | ГГГГ-ММ-ДД — дата проверки значения по источнику (Д1 «дата проверки»). Дата публикации — в реестре |
| 15 | `notes` | строка | нет | см. ниже |

Правила строк:
- **Ключ** `(indicator_id, period, geo_code, dims)` уникален во всём объединении staging и в published. Два источника на одно и то же значение — выбрать лучший, второй упомянуть в `notes`. Альтернативные внешние оценки — через разрез `org` в показателях `*_external` / с `org` в `dims`.
- **Оценка** (`kind=оценка`): `value`, `value_min`, `value_max`, `method_id` обязательны, `value_min ≤ value ≤ value_max`. Диапазон = min–max по методам/источникам (VISION, допущение 1). Если метод один, `value_min = value_max = value` и в `notes` слово «один метод». Если источник дал только диапазон, `value` = середина, в `notes` «value — середина диапазона источника».
- **Факт с диапазоном/округлением** («около 950 тыс.»): `value` = число источника, в `notes` «около»; `value_min/max` можно оставить пустыми.
- **Нет данных**: строку можно не писать вообще (атлас покажет «нет данных»). Явная строка нужна, когда важно объяснить причину: `value`, `value_min`, `value_max`, `kind`, `confidence` пусты, `notes` начинается с `нет данных:` + причина (например «нет данных: портал закрыт для автоматического чтения»).
- **Ноль** — только с `ноль подтверждён` в `notes` (Д5).
- **Расчёт**: `method_id` обязателен; `source_id` — все источники входов через `;`.
- **Гипотеза**: допускается только там, где разрешено каталогом; в атласе показывается с пометкой «не подтверждено».
- `notes` для `факт` из вторичного источника — указать первоисточник словами («Минтранс через РИА Новости»).
- Изменения г/г, доли от итога и «на 1 000 жителей» атлас НЕ считает сам, если они есть в каталоге как показатели; г/г и сезонность для отображения атлас вычисляет из строк (не хранить показатели вида `*_growth`).

---

## 3. Период

Столбец `period` — всегда одно из пяти написаний:

| Гранулярность (`periodicity`) | Формат | Пример | Смысл |
|---|---|---|---|
| `year` | `YYYY` | `2025` | интервал: календарный год; для `point` — «на конец года или дата внутри года неизвестна» (в `notes` формулировка источника) |
| `quarter` | `YYYYQn` | `2026Q3` | календарный квартал |
| `month` | `YYYY-MM` | `2026-08` | интервал: месяц; для `point` — дата внутри месяца неизвестна |
| `date` | `YYYY-MM-DD` | `2025-12-31` | только `point`: значение на дату |
| `range` | `YYYY-MM..YYYY-MM` | `2026-01..2026-09` | только `interval`: произвольный отрезок месяцев включительно (9 месяцев, «зима», полугодие) |

«На дату» и «за период» различаются полем `period_type` показателя в каталоге, а не форматом строки:
- `point` (запасы: парк, разрешения, записи, цены на дату, перевозчики) — допустимы `date`, `month`, `year` (`month` разрешён всегда, если в `periodicity` есть `date`; решение интегратора 2026-12-17); `quarter` и `range` запрещены. Дата неизвестна точнее месяца → `YYYY-MM`.
- `interval` (потоки и средние за период: поездки, выручка, выдано разрешений, средний чек) — допустимы `year`, `quarter`, `month`, `range`; `date` запрещён.
- Сезоны без точных границ у источника: `range` по смыслу (зима 2026 → `2025-12..2026-02`) и в `notes` «границы сезона не указаны источником».
- Нарастающий итог (9М 2026) — только `range`; квартал отдельно — отдельной строкой `YYYYQn`, вычитать нарастающие итоги можно только как `kind=расчёт`.

Как атлас выбирает значение для периода P (P — квартал или год):
- `interval`: строка с `period == P` точно. Строки `month`/`range` видны только в графиках и таблицах со своими подписями.
- `point`: последняя по дате строка, чья дата попадает в P (`YYYY-MM` → последний день месяца, `YYYY` → 31.12). Если в P нет строк — «нет данных», рядом серым «последнее известное: <дата> — <значение>». Уточнение интегратора 2026-12-17: для выпуска, собранного после окончания P, «последнее известное» ищется до даты среза выпуска (`as_of` сборки), а не только до конца P; значение после конца P показывается не как значение периода, а отдельной пометкой «на <дата> (после конца периода)». Это нужно для норм, цен и справочных состояний, проверенных в день сборки. Правило действует только для периода выпуска и более поздних (для 2025Q3 значение декабря 2026 не подставляется).
- Сравнение г/г: тот же P годом ранее, те же `geo_code` и `dims`. Если там нет строки — «нет данных», а не 0 %.

---

## 4. Коды территорий и разрезов

### 4.1 Территории
| Уровень (`geo_levels`) | Формат кода | Пример | Источник истины |
|---|---|---|---|
| `country` | `RU` | `RU` | — |
| `fd` | `FD-XXX` | `FD-URA` | `data/reference/federal_districts.csv` (1a) |
| `region` | `RU-XX` / `RU-XXX` | `RU-SVE` | `data/reference/regions.csv` (1a) |
| `city` | `<код субъекта>.<транслит>` | `RU-SVE.ekaterinburg` | `data/reference/cities.csv` (1b) |
| `world` | `WORLD` | `WORLD` | все рынки компании, вне иерархии РФ (GTV Яндекса) |

Федеральные округа: `FD-CEN` Центральный, `FD-NWE` Северо-Западный, `FD-SOU` Южный, `FD-NCA` Северо-Кавказский, `FD-VOL` Приволжский, `FD-URA` Уральский, `FD-SIB` Сибирский, `FD-FEA` Дальневосточный.

Субъекты: 83 субъекта — коды ISO 3166-2:RU (`iso_official=1`), например `RU-MOW`, `RU-SPE`, `RU-MOS`, `RU-TA`, `RU-KHM`. ISO 3166-2:RU не содержит **шести** из 89 субъектов; для них проект задаёт собственные коды (`iso_official=0`), не пересекающиеся с ISO:

| Код проекта | Субъект |
|---|---|
| `RU-CR` | Республика Крым |
| `RU-SEV` | г. Севастополь |
| `RU-DON` | Донецкая Народная Республика |
| `RU-LUG` | Луганская Народная Республика |
| `RU-ZAP` | Запорожская область |
| `RU-KHE` | Херсонская область |

Это коды для учёта в проекте, не позиция по статусу территорий. Отдельно от кодов: на карте нет 4 субъектов без открытых границ OSM (ARCHITECTURE §10; ожидаемо `RU-DON`, `RU-LUG`, `RU-ZAP`, `RU-KHE`, точный список фиксирует 1e по данным) — у них `on_map=0` в `regions.csv`.

Города: `<код субъекта>.<транслит названия>`; транслит — строчные латинские по таблице ICAO Doc 9303 (а a, б b, в v, г g, д d, е e, ё e, ж zh, з z, и i, й i, к k, л l, м m, н n, о o, п p, р r, с s, т t, у u, ф f, х kh, ц ts, ч ch, ш sh, щ shch, ъ ie, ы y, ь —, э e, ю iu, я ia); пробел и дефис → `-`. Примеры: `RU-NIZ.nizhnii-novgorod`, `RU-TA.naberezhnye-chelny`, `RU-ROS.rostov-na-donu`, `RU-MOW.moskva`. Код не меняется при переименовании города.

Города федерального значения (Москва, Санкт-Петербург, Севастополь): данные пишутся **на код субъекта** (`RU-MOW`, `RU-SPE`, `RU-SEV`); строки с `RU-MOW.moskva` и т.п. запрещены (проверка G2). В `cities.csv` они есть с `is_federal_city=1`, атлас в разделе «Города» берёт их значения из субъекта.

Агломерации («Московский регион») отдельным кодом не ведутся: пишутся части (Москва и МО) отдельно; если источник дал только сумму — строка не пишется, число в `notes` соседних строк и в отчёте задачи.

### 4.2 Справочники — источник истины
Код, которого нет в справочнике, в данных запрещён (K4). Пока справочник не влит (до слияния 1a/1b), проверка кода — только по формату, с предупреждением.

### 4.3 Разрезы (`dims`)
Закрытые словари (другие значения — только через интегратора):

| Ключ | Значения |
|---|---|
| `basis` | `bank_cards`, `official`, `calc`, `trips`, `turnover`, `gtv`, `records`, `permits`, `vehicles` |
| `payer` | `individuals`, `legal` (ставка НПД, eco.npd_rate; добавлено интегратором 2026-12-17) |
| `stat` | `avg`, `median`, `min`, `max` |
| `legal_form` | `selfemployed` (НПД), `ie` (ИП), `legal` (юрлицо) |
| `powertrain` | `ice`, `hev`, `phev`, `erev`, `bev`, `cng`, `lpg` |
| `vehicle_class` | `A`, `B`, `C`, `D`, `E`, `J` (SUV), `M` (минивэн) — европейская классификация сегментов |
| `fuel` | `ai92`, `ai95`, `dt`, `lpg` |
| `tariff` | `home`, `fast_charge` |
| `charger_type` | `ac`, `dc` |
| `position` | `fleet_leasing` (таксопарк в лизинге), `selfemployed` (самозанятый на своей машине) |
| `scenario` | `base`, `pess`, `opt` |
| `segment` | `passenger_cars`, `taxi` |
| `program` | `fleet_renewal`, `ev`, `leasing`, `other` |
| `cost_item` | `fuel`, `energy`, `fleet_renewal`, `depreciation`, `leasing_interest`, `insurance`, `maintenance`, `tires`, `labor`, `it_commission`, `medical_waybill`, `parking`, `taxes`, `other` |
| `topic` | значения `topic` из §6 |
| `age_band` | `N-M` (лет, N включительно, M исключительно) или `N+`; например `0-3`, `3-5`, `5+` |
| `year_band` | `YYYY-YYYY` (оба включительно) или `YYYY` |

Открытые словари (значение — id из справочника):
| Ключ | Значение |
|---|---|
| `make` | `make_id` из `vehicles.csv` |
| `model` | `model_id` из `vehicles.csv` (вместе с `model` пишется и `make`) |
| `aggregator` | `aggregator_id` из `aggregators.csv` |
| `org` | слаг организации-автора `^[a-z0-9-]+$`. Используйте существующие: `autostat`, `meft`, `obshchestvennyi-sovet-taksi`, `businesstat`, `raex`, `bank-russkii-standart`, `sberindex`, `mintrans`, `minpromtorg`, `rosstat`, `yandex`, `maxim`, `eiler` (Эйлер; добавлен 2026-12-18), `mos` (Правительство Москвы). Новый слаг — можно, указать в отчёте задачи |

Пример: `dims` = `make=chery;model=chery.tiggo-4-pro`, `aggregator=maxim;stat=avg`.

---

## 5. Каталог показателей `data/indicators.yml`

Заполнен архитектором: **96 показателей**, 8 блоков (`mkt` 18, `prt` 11, `flt` 16, `ren` 15, `eco` 18, `ele` 5, `reg` 5, `fct` 8). Поля записи описаны в шапке файла: `id, block, section, name_ru, definition, unit, period_type, periodicity, allowed_kinds, geo_levels, dims, additive, bounds, scenario_order (fct), kpi, map, priority, invariants`.

Правила:
- `id` = `<блок>.<имя_snake_case>`; после выпуска не переименовывается и не переопределяется (только новый id + ERRATA).
- `priority: core` — показатель обязан быть в атласе v1 хотя бы как «нет данных» по РФ; `extended` — показывается, если есть данные.
- `additive: true` — сумма по субъектам ≤ РФ (I2), сумма городов ≤ субъект.
- Нормы (законы, сроки) — не показатели, а таблица §6.
- Новый показатель добавляет только интегратор по заявке в отчёте задачи (§14.4): id, определение, единица, источник. Исполнитель не пишет строк с несуществующим id.

Соответствие 24 показателей R0 — §16.

---

## 6. Нормы регулирования `regulations.csv`

`data/staging/regulations.csv` (владелец 2f) → `data/published/regulations.csv`. Одна строка = один нормативный акт (или проект) на одной территории.

| Столбец | Обязателен | Правило |
|---|---|---|
| `norm_id` | да | слаг `^[a-z0-9][a-z0-9-]{2,60}$`, например `fz-116-2025`, `ru-mow-pp-123-2026` |
| `level` | да | `federal`, `regional`, `municipal` |
| `geo_code` | да | `RU` для федеральных; код субъекта/города для остальных |
| `topic` | да | `localization`, `permits`, `registry`, `insurance`, `medical_waybill`, `driver_requirements`, `color_marking`, `aggregators`, `self_employed`, `subsidies`, `social_taxi`, `ev`, `tariffs`, `other` |
| `doc_type` | да | `ФЗ`, `указ`, `ПП РФ`, `приказ`, `закон субъекта`, `постановление субъекта`, `приказ субъекта`, `муниципальный акт`, `проект`, `другое` |
| `doc_number` | нет | реквизиты как в документе («от 23.05.2025 № 116-ФЗ») |
| `title` | да | название акта |
| `adopted`, `effective_from`, `effective_to` | нет | ГГГГ[-ММ[-ДД]] |
| `status` | да | `действует`, `принят, не вступил`, `проект`, `утратил силу`, `приостановлен` |
| `summary` | да | суть своими словами, ≤ 300 символов (не копировать текст закона) |
| `source_id` | да | id из реестра; ссылка — на официальный текст, если доступен |
| `as_of` | да | дата проверки |
| `notes` | нет | |

Ключ `(norm_id, geo_code)`. Переходные сроки по территориям (116-ФЗ: Калининград и Сибирь до 01.03.2028, Дальний Восток до 01.03.2030) — отдельные строки одного `norm_id` с разными `geo_code` и `effective_from`, плюс показатель `reg.localization_deadline_year` по каждому субъекту.

---

## 7. Реестр источников

### 7.1 Файлы и id
- Реестр разбит по задачам: `sources/registry/<префикс>.csv`. Каждый файл пишет только его задача → нет конфликтов слияния. `pipeline publish` склеивает все файлы в `data/published/sources.csv`.
- `source_id` = `<префикс>.<слаг>`, `^[a-z0-9]+\.[a-z0-9][a-z0-9-]{1,60}$`; префикс = имя файла. Пример: `mkt.yandex-ir-3q26`, `flt.autostat-taxi-2026-08-06`.
- Префиксы: `r0` (Ф0), `rgn` (1a), `cty` (1b), `veh` (1c), `agg` (1d), `map` (1e), `mkt` (2a), `prt` (2b), `flt` (2c), `ren` (2d), `eco` (2e), `reg` (2f), `msz` (3a), `tco` (3b), `fcs` (3c), `atl` (Ф4).
- Один документ = одна запись. Перед добавлением найдите URL во всех `sources/registry/*.csv` (`grep -rF "<url>" sources/registry/`); если есть — ссылайтесь на чужой `source_id` (чужой файл не правьте). Дубли URL после слияния параллельных веток — предупреждение R2, их сводит интегратор.
- `source_id` после выпуска не удаляется и не переименовывается.

### 7.2 Столбцы `sources/registry/*.csv`
`source_id, url, org, title, doc_type, published, checked, access, primary, license, archive_url, raw_path, sha256, notes`

| Столбец | Обязателен | Правило |
|---|---|---|
| `url` | да | прямой URL документа (Д4), `http(s)://` |
| `org` | да | организация-автор (для СМИ — издание; первоисточник — в `notes`) |
| `title` | да | заголовок документа |
| `doc_type` | да | `отчёт`, `финотчётность`, `пресс-релиз`, `статья СМИ`, `НПА`, `набор данных`, `реестр`, `сайт компании`, `презентация`, `справочник`, `другое` |
| `published` | нет | ГГГГ[-ММ[-ДД]] |
| `checked` | да | ГГГГ-ММ-ДД, последняя проверка ссылки |
| `access` | да | `открыт`, `частично`, `заблокирован`, `платный` (платные данные не используем, только цитаты из открытых анонсов) |
| `primary` | да | `первичный`, `вторичный` |
| `license` | нет | условия использования, если указаны |
| `archive_url` | нет | копия web.archive.org, если удалось сделать |
| `raw_path`, `sha256` | нет | снимок в `sources/raw/` (§7.3) |

### 7.3 Снимки `sources/raw/`
`sources/raw/<source_id>/<файл>` + `sources/raw/<source_id>/SHA256SUMS` (формат `sha256sum`). Класть только файлы ≤ 5 МБ с открытой лицензией или официальные документы госорганов; чужие отчёты и статьи СМИ целиком НЕ класть (AGENTS §4) — для них только URL + `archive_url`. Снимки неизменяемы.

---

## 8. Справочники `data/reference/`

| Файл | Владелец | Столбцы | Ключ |
|---|---|---|---|
| `federal_districts.csv` | 1a | `geo_code, name_ru, source_id, notes` | 8 строк |
| `regions.csv` | 1a | `geo_code, iso_official, name_ru, name_short, subject_type, fd_code, oktmo, okato, population_2025, population_2026, population_source_id, on_map, capital_geo_code, notes` | 89 строк |
| `cities.csv` | 1b | `geo_code, name_ru, region_code, is_federal_city, oktmo, lat, lon, population_2025, population_2026, pop_group, population_source_id, notes` | 65 строк (по населению на 01.01.2026, иначе 2025) |
| `vehicles.csv` | 1c | `model_id, make_id, make_name, model_name, aliases, vehicle_class, powertrain, brand_country, assembly_in_ru, localization_status, localization_listed_from, localization_source_id, notes` | `model_id` |
| `aggregators.csv` | 1d | `aggregator_id, name_ru, brand, entity_type, legal_name, inn, ogrn, parent_group, website, source_id, notes` | `aggregator_id` |

Детали:
- `regions.subject_type`: `республика`, `край`, `область`, `город федерального значения`, `автономная область`, `автономный округ`. `oktmo` — 8 цифр, `okato` — 2 цифры. Население — целые человеки на 1 января; неизвестно — пусто (не 0). `on_map` — 1 у 85 субъектов из `maps/regions.topo.json` (до готовности 1e ставить по ожиданию §4.1, 1e сверяет).
- `cities.pop_group` ∈ `1000+`, `500-999`, `400-499`, `300-399` (тыс. чел., по `population_2026`, иначе `population_2025`) — Д6. `lat/lon` — WGS84, десятичные градусы, 4 знака.
- `vehicles`: `model_id` = `<make_id>.<слаг модели>` (`lada.vesta`, `haval.jolion`, `evolute.i-pro`); `aliases` — варианты написания через `|` (для нормализации реестров); `vehicle_class` — §4.3 или `unknown`; `powertrain` — основное исполнение модели, иначе `unknown`; `assembly_in_ru` ∈ `да`/`нет`/`нет данных`; `localization_status` ∈ `listed` (в перечне Минпромторга), `not_listed`, `unknown`; при `listed` обязательны `localization_listed_from` и `localization_source_id`.
- `aggregators.entity_type` ∈ `агрегатор`, `служба заказа`, `таксопарк`, `лизингодатель`, `другое`; `inn` — 10 или 12 цифр. Присутствие по городам — не столбец, а показатель `prt.aggregator_presence` (staging-файл задачи 1d).
- Справочники пишутся только через `csv`; ссылки на источник — `source_id` из реестра задачи.

---

## 9. `data/datapackage.json`

Готов (архитектор). Frictionless Data Package (`tabular-data-package`), ресурсы: `indicators`, `regulations`, `sources` (все — `published/`), `federal_districts`, `regions`, `cities`, `vehicles`, `aggregators` (`reference/`). Пути — относительно `data/`. У `indicators` нет `primaryKey` (пустой `dims` — допустимое значение); уникальность ключа проверяет K9. Лицензия данных — `TBD` до решения владельца. Меняет только интегратор, синхронно с этим файлом.

---

## 10. Конвейер

### 10.1 Окружение
- Python 3.12, uv, `pyproject.toml` + `uv.lock` (Ф0). Зависимости: `duckdb`, `jinja2`, `pyyaml`, `markdown-it-py`; dev-группа: `pytest`, `frictionless` (только для проверки `datapackage.json` в pytest; конвейер от него не зависит).
- Node в конвейере не используется. Node/npm допустимы только как разовые инструменты с закреплёнными версиями: выборочная сборка ECharts (Ф4) и mapshaper (1e); их результат коммитится.
- Новая зависимость — только через интегратора.

### 10.2 Команды
| Команда | Что делает | Модуль (владелец) |
|---|---|---|
| `uv run python -m pipeline validate` | проверяет каталог, реестр, справочники, все `data/staging/*.csv` и `data/published/*` по правилам §12; код 1 при ошибке | `validate.py` (Ф0) |
| `uv run python -m pipeline publish` | validate → склейка staging → `data/published/indicators.csv` (сортировка `indicator_id, geo_code, period, dims`), `regulations.csv`, `sources.csv`, `catalog.json`; детерминированно (повторный запуск не меняет файлы) | `publish.py` (Ф0) |
| `uv run python -m pipeline coverage --period 2026Q3 --out research/coverage_2026Q3.md` | таблица «показатель × территория × квартал: есть / нет данных» | `coverage.py` (Ф0) |
| `uv run python -m pipeline model market\|tco\|forecast` | пересчёт модели → `data/staging/model_<name>.csv` | `models/<name>.py` (3a/3b/3c) |
| `uv run python -m pipeline build --period 2026Q3 --out atlas/atlas-2026Q3.html [--synthetic]` | сборка одного HTML из published + reference + карта + vendor; `--synthetic` — синтетические данные с плашкой «СИНТЕТИЧЕСКИЕ ДАННЫЕ», только для `atlas-preview.html` | `build.py`, `synthetic.py` (Ф4) |
| `uv run python -m pipeline snapshot 2026Q3` | копия `data/published/*`, `data/reference/*`, `data/indicators.yml`, `methodology/` в `snapshots/2026Q3/` + `MANIFEST.json` (sha256); отказ, если каталог существует | `snapshot.py` (Ф0) |

`pipeline/cli.py` (Ф0) регистрирует все подкоманды и вызывает `pipeline.<модуль>.run(args)` с ленивым импортом, чтобы Ф3/Ф4 не правили `cli.py`. `pipeline/schema.py` (Ф0) — единственное место с константами: столбцы, enum'ы, регулярные выражения периодов и кодов; остальные модули импортируют их оттуда.

Пакет:
```
pipeline/__init__.py  __main__.py  cli.py  schema.py  io.py (чтение/запись CSV, YAML)
pipeline/catalog.py  registry.py  reference.py  validate.py  publish.py  coverage.py  snapshot.py   (Ф0)
pipeline/models/__init__.py (Ф0, пустой)  market.py (3a)  tco.py (3b)  forecast.py (3c)
pipeline/build.py  atlas_data.py  synthetic.py   (Ф4)
```

### 10.3 Сборка HTML
Jinja2-шаблон `templates/atlas.html.j2` + `templates/atlas.js` + `templates/atlas.css`. В HTML всё встроено:
- JS библиотек — `<script>` с содержимым файла (последовательность `</script` экранируется как `<\/script`); CSS — `<style>`.
- Данные — `<script type="application/json" id="atlas-data">…</script>` (§11.1); карта — `<script type="application/json" id="atlas-map">` (TopoJSON как есть).
- Методики — `methodology/*.md`, отрендеренные `markdown-it-py` в HTML при сборке.
- Ни одного внешнего `src=`/`href=` на ресурсы, ни одного `fetch`/XHR; внешние ссылки допустимы только как `<a href>` на источники.

### 10.4 `vendor/`
```
vendor/manifest.json                     [{name, version, license, source_url, files:[{path, sha256}]}]
vendor/echarts/echarts.custom.min.js     ECharts 6.1.0, Apache-2.0, выборочная сборка
vendor/echarts/LICENSE, NOTICE
vendor/tabulator/tabulator.min.js, tabulator.min.css, LICENSE     Tabulator 6.7.1, MIT
vendor/topojson-client/topojson-client.min.js, LICENSE            topojson-client 3.1.0, ISC
vendor/build/echarts/{package.json, package-lock.json, entry.js, build.sh}   воспроизводимая сборка ECharts
```
Выборочная сборка ECharts: `echarts/core` + графики `MapChart, BarChart, LineChart, ScatterChart, PieChart, SankeyChart` (воронка парка) + компоненты `GeoComponent, GridComponent, TooltipComponent, LegendComponent, VisualMapComponent, TitleComponent, DatasetComponent, MarkLineComponent, DataZoomComponent` + `CanvasRenderer`; сборка esbuild с минификацией. Источник библиотек — npm (доступен из облака). Версии меняет только Ф4/интегратор с обновлением `manifest.json`.

---

## 11. Атлас

### 11.1 Встроенные данные (`#atlas-data`)
Колоночный JSON, словари вместо повторяющихся строк:
```json
{
  "meta": {"atlas_version": "2026Q3", "built_at": "2026-12-20T12:00:00Z", "git_commit": "abc1234",
           "default_period": "2026Q3", "periods": ["2025", "2025Q1", "…", "2026Q3"],
           "data_as_of": "2026-12-17", "synthetic": false},
  "dict": {"indicator": ["flt.permits_active", "…"], "period": ["2025", "2026-08", "…"],
           "geo": ["RU", "RU-SVE", "…"], "dims": ["", "powertrain=bev", "…"],
           "unit": ["разрешений", "…"], "kind": ["факт", "расчёт", "оценка", "гипотеза"],
           "confidence": ["высокая", "средняя", "низкая"], "source": ["r0.mintrans-itogi-2025", "…"],
           "method": ["market_size.trips-x-check", "…"]},
  "rows": {"i": [0], "p": [0], "g": [0], "d": [0], "v": [950000], "lo": [null], "hi": [null],
           "k": [0], "c": [1], "s": [[0]], "m": [null], "pg": ["с. 37"], "n": [""],
           "b": ["2026Q3"]},
  "indicators": [{"id": "…", "name_ru": "…", "definition": "…", "unit": "…", "block": "flt",
                  "section": "fleet", "period_type": "point", "kpi": true, "map": true, "priority": "core"}],
  "geo": {"fd": [{"code", "name"}], "regions": [{"code", "name", "fd", "pop", "on_map"}],
          "cities": [{"code", "name", "region", "lat", "lon", "pop", "group", "federal"}]},
  "reference": {"vehicles": [], "aggregators": []},
  "sources": [{"id", "org", "title", "url", "published", "checked", "primary", "access"}],
  "regulations": [{"…": "все столбцы §6"}],
  "methodology": [{"id": "market_size", "title": "…", "html": "…"}],
  "errata": [{"date", "file", "was", "now", "reason"}]
}
```
- Все массивы в `rows` одной длины; `null` — пусто. `b` — «корзина» периода для фильтра: квартал/год для `interval` совпадает с `period`; для `point` — квартал, содержащий дату (`YYYY` → `YYYYQ4`); для `month`/`range` — `null`.
- `s` — список индексов источников (у расчёта их несколько). `errata` — разбор таблицы ERRATA.md.
- Бюджет размера: данные ≤ 3 МБ, весь файл ≤ 8 МБ (A1).

### 11.2 Разделы (порядок прокрутки; `section` в каталоге)
`header` (период, полнота данных, дата среза, версия) → `kpi` (плитки `kpi: true`) → `map` (хороплет по показателям `map: true`; переключатель абсолют / на 1 000 жителей / г/г) → `market` → `regions` (все 89, рейтинг и таблица) → `cities` (65, фильтр подгруппы 300–400 тыс.) → `aggregators` (матрица город × агрегатор, комиссии) → `fleet` (воронка записи → разрешения → автомобили → на линии; марки, возраст, классы) → `renewal` → `economics` (TCO: две позиции рядом, У4) → `electrification` → `regulation` (лента норм из §6 + показатели `reg.*`) → `forecast` (3 сценария до 2030) → `methodology` → `sources` (реестр) → `errata`. Раздел `market` добавлен к списку R0_REPORT §8.1, т.к. рынок — отдельный блок VISION. Раздел без данных показывается с заголовком и «нет данных».

### 11.3 Адрес вида
`#period=2026Q3&geo=RU-SVE&ind=flt.vehicles_permitted&sec=fleet`. Ключи: `period` (год или квартал из `meta.periods`), `geo` (любой код §4.1), `ind` (показатель карты), `sec` (раздел для прокрутки). Неизвестное значение → значение по умолчанию (`default_period`, `RU`, первый `map: true` показатель с данными). Атлас обновляет адрес при выборе (`history.replaceState`) и читает его при загрузке и `hashchange`. Больше ничего не сохраняет (нет localStorage, cookies).

### 11.4 Отображение значений
| Случай | Показ |
|---|---|
| `факт` | число; значок «Ф» |
| `расчёт` | число; значок «Р»; подсказка — `method_id` |
| `оценка` | «≈ число» + «(min–max)» мелко; значок «О»; ссылка на методику |
| `гипотеза` | число курсивом + «не подтверждено» |
| нет строки / пустое значение | серый текст «нет данных» (никогда 0 и никогда пустая клетка); на карте — серая штриховка, в легенде «нет данных» |
| `point` без значения в P | «нет данных» + серым «последнее: <дата> — <число>» |
| `confidence=низкая` | значение бледнее, в подсказке «низкая достоверность» |
- Формат чисел: `ru-RU`, неразрывный пробел между тысячами, десятичная запятая; единица — из каталога.
- Наведение на число: показатель, период, территория, тип, достоверность, `source_id`, страница; клик ведёт к строке реестра в разделе `sources` (якорь `#src-<source_id>` внутри раздела, не меняя параметры адреса).
- Под картой всегда: «Нет на карте (нет открытых границ), данные — в таблицах: <список субъектов с on_map=0>».
- В подвале и под картой: «Границы субъектов: © участники OpenStreetMap, ODbL 1.0» со ссылкой `https://www.openstreetmap.org/copyright`; в разделе `sources` — лицензии библиотек из `vendor/manifest.json`.
- Плашка версии: «Атлас 2026Q3, данные на <data_as_of>, сборка <git_commit>. Актуальная версия — Releases репозитория».

---

## 12. Автопроверки

Два уровня:
1. `python3 tests/check_repo.py` — **только stdlib**, работает в Actions без uv. Ядро (Ф0) + автоматически импортирует каждый `tests/checks/*.py`, у которого есть функция `run(root: pathlib.Path) -> tuple[list[str], list[str]]` (ошибки, предупреждения). Ошибки → код 1; предупреждения печатаются, код 0. Каталог читается из `data/published/catalog.json` (YAML stdlib не читает).
2. `uv run pytest` — тесты конвейера, моделей и сборки (`tests/test_*.py`).

Существующие проверки сохраняются: П1, Л1, Д1–Д6 (Д1–Д5 Ф0 ограничивает файлом `data/national/indicators_R0.csv`, иначе они ловят новый `published/indicators.csv`), С1.

| Код | Что проверяет | Файл (владелец) |
|---|---|---|
| K1 | заголовок staging/published CSV — ровно столбцы §2 в том же порядке | `tests/check_repo.py` (Ф0) |
| K2 | `indicator_id` есть в каталоге | то же |
| K3 | `period` по §3 и допустим для `period_type`/`periodicity` | то же |
| K4 | `geo_code` есть в справочнике (до 1a/1b — по формату, предупреждение) и уровень ∈ `geo_levels` | то же |
| K5 | `dims`: формат, ключи по алфавиту, ключи ∈ `dims` показателя, значения по §4.3 / справочникам | то же |
| K6 | `unit` = `unit` каталога | то же |
| K7 | `kind` ∈ `allowed_kinds`, `confidence` из enum | то же |
| K8 | каждый `source_id` есть в реестре | то же |
| K9 | уникален ключ `(indicator_id, period, geo_code, dims)` по объединению всех staging и в published | то же |
| K10 | `оценка`: value/min/max/method_id заполнены, `min ≤ value ≤ max`; `min=max` только с «один метод» | то же |
| K11 | любая строка с min/max: `min ≤ value ≤ max`; `bounds` каталога соблюдены | то же |
| K12 | ноль только с «ноль подтверждён» (Д5) | то же |
| K13 | пустое `value` только при `notes`, начинающемся с «нет данных:»; тогда kind/confidence пусты | то же |
| K14 | `as_of` — дата ГГГГ-ММ-ДД, не позже сегодняшней; `расчёт`/`оценка` имеют `method_id`; `факт` имеет `source_page` | то же |
| K15 | `data/published/*` совпадает с результатом `publish` (нет ручных правок) | `tests/test_publish.py` (Ф0) |
| R1 | реестр: столбцы §7.2, формат `source_id`, префикс = имя файла, уникальность по всем файлам, URL `http(s)://`, даты, enum'ы | `tests/check_repo.py` (Ф0) |
| R2 | дубли URL между файлами реестра — предупреждение | то же |
| R3 | `raw_path` существует и sha256 совпадает с `SHA256SUMS` | то же |
| M1 | каждый `method_id` найден в `methodology/<файл>.md` строкой `method_id: <файл>.<метод>` | то же |
| CT1 | `catalog.json` соответствует `indicators.yml`; в каталоге уникальные id, поля и enum'ы по §5 | `tests/test_catalog.py` (Ф0) |
| CT2 | `datapackage.json` валиден (frictionless) и совпадает со столбцами §2, §6, §7, §8 | `tests/test_datapackage.py` (Ф0) |
| I1 | воронка: для одного `geo_code` и одной корзины `b`: `flt.vehicle_records ≥ flt.permits_active ≥ flt.vehicles_permitted ≥ flt.vehicles_on_line` (последние значения в корзине) | `tests/check_repo.py` (Ф0) |
| I2 | `additive`: сумма субъектов ≤ РФ × 1,005; сумма городов субъекта ≤ субъект × 1,005 (одинаковые period и dims) | то же |
| I3 | скачок > 50 % к предыдущему кварталу/году у той же серии — предупреждение, если в `notes` нет «скачок проверен» | то же |
| I4 | `scenario_order: asc` → pess ≤ base ≤ opt (`desc` — наоборот) для каждого периода/территории | то же |
| G1 | `regions.csv`: 89 строк, коды уникальны и по §4.1, 83 `iso_official=1` + 6 кодов проекта, `fd_code` есть, `on_map=1` у 85 | `tests/checks/reference_regions.py` (1a) |
| G2 | `cities.csv`: 65 строк ≥ 300 тыс., `pop_group` по Д6, `region_code` есть, префикс кода = `region_code`, lat 41–82, lon 19–180 или −180…−168; в данных нет кодов `is_federal_city=1` | `tests/checks/reference_cities.py` (1b) |
| G3 | `vehicles.csv`: `model_id` уникален, префикс = `make_id`, enum'ы; `listed` ⇒ дата и источник | `tests/checks/reference_vehicles.py` (1c) |
| G4 | `aggregators.csv`: id уникален, ИНН 10/12 цифр с верной контрольной суммой, `source_id` есть | `tests/checks/reference_aggregators.py` (1d) |
| G5 | `maps/regions.topo.json` ≤ 400 КБ, 85 объектов, свойство `geo_code` у каждого, множество кодов = `on_map=1` в `regions.csv`, все долготы в [19, 191] (антимеридиан сдвинут) | `tests/checks/map.py` (1e) |
| T1 | сумма `eco.tco_by_item` по `cost_item` = `eco.tco_per_km` (±0,5 %) | `tests/test_model_tco.py` (3b) |
| F1 | `fct.*` 2025 base = факт 2025 (±1 %), периоды 2025…2030 без пропусков, 3 сценария | `tests/test_model_forecast.py` (3c) |
| F2 | `scenarios.yml` по схеме §13.2 | то же |
| MS1 | `mkt.turnover` 2025: диапазон покрывает внешние оценки или в `methodology/market_size.md` есть раздел «Расхождение с внешними оценками» | `tests/test_model_market.py` (3a) |
| A1 | каждый `atlas/*.html` ≤ 8 МБ; нет `<script src=`, `<link href=` на внешние ресурсы, `fetch(`, `XMLHttpRequest`, `import(` | `tests/checks/atlas.py` (Ф4) |
| A2 | в атласе есть строка атрибуции OSM/ODbL и подпись о субъектах без границ | то же |
| A3 | headless-проверка: открытие без сети (0 запросов), отрисовка карты, смена периода < 0,5 с, клик по региону фильтрует таблицу | `tests/test_build.py` (Ф4, Playwright через `uv run --with playwright`, в Actions — отдельный job) |
| V1 | `vendor/manifest.json`: файлы есть, sha256 совпадают, рядом LICENSE | `tests/checks/atlas.py` (Ф4) |
| SN1 | `snapshots/*/MANIFEST.json`: sha256 всех файлов совпадают (снимки неизменяемы) | `tests/check_repo.py` (Ф0) |

---

## 13. Методические контракты (Ф3 и расчёты)

### 13.1 `methodology/<файл>.md`
Один файл на тему; владелец — задача (§14). Обязательная структура:
```
# <Название>
Статус: черновик | принято. Версия: N. Дата: ГГГГ-ММ-ДД.
## Определение            что оцениваем, связь с indicator_id каталога
## Входные данные         таблица: indicator_id / источник → роль
## Методы
### <Метод>
method_id: <файл>.<слаг>
Формула, допущения (каждое — с источником или пометкой «допущение аналитика»), шаги.
## Диапазон               как получены value_min/value_max (min–max по методам/источникам)
## Проверки               что сверено, с чем, результат
## Ограничения
## История изменений
```
Файлы: `calc.md` (Ф0: общие расчёты — `calc.per-1000`, `calc.share`, `calc.unit-conversion`, `calc.ytd-difference`, `calc.daily-average`, `calc.external-estimate` — внешняя оценка одного источника, «один метод»), `market_size.md` (3a), `tco.md` (3b), `forecast.md` (3c), `fleet.md` (2c: дедупликация реестров, нормализация марок), `renewal.md` (2d: отбор договоров Федресурса, выбытие), `participants.md` (2b), `market.md` (2a: сезонность), `economics.md` (2e), `regulation.md` (2f: отбор контрактов соцтакси).

### 13.2 `data/models/scenarios.yml` (3c)
```yaml
version: 1
base_year: 2025
horizon: 2030
scenarios:
  base: {name_ru: "Базовый", narrative: "…"}
  pess: {name_ru: "Пессимистичный", narrative: "…"}
  opt:  {name_ru: "Оптимистичный", narrative: "…"}
parameters:
  - id: fleet_growth            # слаг параметра
    name_ru: "Рост парка такси"
    unit: "% г/г"
    rationale: "почему такие значения"   # обязательно
    source_id: [fcs.xxx]                  # или [] и rationale начинается с «допущение аналитика»
    values:                                # годы base_year+1 … horizon, все три сценария
      base: {2026: 3.0, 2027: 3.0, 2028: 2.5, 2029: 2.5, 2030: 2.0}
      pess: {…}
      opt:  {…}
```
`data/models/tco.yml` (3b): `models:` (список `model_id` топ-10, у каждого `powertrain`), `positions:` (`fleet_leasing`, `selfemployed` с параметрами: срок, пробег, ставка, налоги), `assumptions:` (id, значение, единица, `source_id` или «допущение аналитика»). Модели читают входы только из `data/published/indicators.csv` + yml, пишут только свой `data/staging/model_<name>.csv`.

### 13.3 Запись результатов моделей
`kind=оценка` (или `расчёт`, если формула детерминирована и входы — факты), `value_min/value_max` обязательны для оценок, `method_id` = метод из своего файла, `source_id` = источники входов + свой реестр, `confidence` не выше самой низкой достоверности ключевого входа, `as_of` = дата пересчёта. Модели детерминированы: повторный запуск даёт тот же файл.

---

## 14. Распределение задач и владение файлами

### 14.1 Общие правила
- Каждая задача — отдельная ветка от ветки интеграции: `claude/<код>-<слаг>` (например `claude/f2a-market`). Ветку интеграции назначает интегратор.
- Задача меняет **только** файлы из своей строки таблицы. Нужно изменить чужой файл — запишите заявку в отчёт задачи; интегратор внесёт.
- **Только интегратор** меняет: `AGENTS.md`, `DECISIONS.md`, `STATE.md`, `STATUS.md`, `ERRATA.md`, `PLAN.md`, `ROADMAP.md`, `README.md`, `CONTRACTS.md`, `ARCHITECTURE.md`, `data/indicators.yml`, `data/datapackage.json`, `pyproject.toml`/`uv.lock` (после Ф0), `tests/check_repo.py` (после Ф0), `data/published/*` (запуск `publish`), `.github/workflows/*` (кроме Ф0 и Ф5).
- Исполнитель не коммитит `data/published/*` (кроме Ф0) — только staging; публикует интегратор.
- Исключение по `data/staging/r0.csv`: задача блока может удалить оттуда строки своих `indicator_id`, перенеся их (проверенными) в свой staging-файл, — иначе K9 сработает на дубле ключа.
- Перед коммитом: `python3 tests/check_repo.py` и `uv run python -m pipeline validate` (после Ф0) проходят.
- Итог сессии исполнитель пишет в свой отчёт задачи (§14.4), а не в STATUS.md.

### 14.2 Таблица задач
| Задача | Может менять (владение) | Вход | Готово, когда |
|---|---|---|---|
| **Ф0** Каркас | `pyproject.toml`, `uv.lock`, `.gitignore`, `.github/workflows/checks.yml`, `pipeline/{__init__,__main__,cli,schema,io,catalog,registry,reference,validate,publish,coverage,snapshot}.py`, `pipeline/models/__init__.py`, `tests/check_repo.py`, `tests/checks/__init__.py`, `tests/test_{publish,catalog,datapackage,pipeline_core}.py`, `sources/registry/r0.csv`, `data/staging/r0.csv`, `data/published/*`, `methodology/calc.md`, `research/tasks/F0.md` | этот файл, `indicators.yml`, `datapackage.json`, `indicators_R0.csv`, §16 | все команды §10.2 кроме build/model работают; 24 R0-показателя в `published/indicators.csv` по §16; проверки K*, R*, M1, I1–I4, SN1, CT1, CT2, K15 реализованы и проходят; Actions зелёный (job stdlib + job uv/pytest) |
| **1a** Субъекты | `data/reference/{regions,federal_districts}.csv`, `sources/registry/rgn.csv`, `sources/raw/rgn.*`, `tests/checks/reference_regions.py`, `research/tasks/1a.md` | §4.1, §8; список ISO — `pycountry` (PyPI) или Википедия; население — Росстат через вторичные источники с пометкой | G1 проходит; сумма населения ≈ РФ (±0,5 %) по источнику или расхождение объяснено в отчёте |
| **1b** Города | `data/reference/cities.csv`, `sources/registry/cty.csv`, `tests/checks/reference_cities.py`, `research/tasks/1b.md` | `cities_300k_R0.csv`, коды 1a (до слияния — по §4.1) | G2 проходит; у всех городов координаты и источник населения |
| **1c** Марки/модели | `data/reference/vehicles.csv`, `sources/registry/veh.csv`, `tests/checks/reference_vehicles.py`, `research/tasks/1c.md` | перечень Минпромторга (через открытые публикации), R0 N07/N08/N10 | G3; топ-30 моделей парка есть; у каждой — `listed` с источником или `not_listed`/`unknown` |
| **1d** Агрегаторы | `data/reference/aggregators.csv`, `data/staging/aggregators_presence.csv` (только `prt.aggregator_presence`), `sources/registry/agg.csv`, `tests/checks/reference_aggregators.py`, `research/tasks/1d.md` | ЕГРЮЛ/сайты компаний, коды городов §4.1 | G4; у каждого ИНН и источник; присутствие в 65 городах для Яндекса, Максима, inDrive, DiDi — 1 или явная строка «нет данных» |
| **1e** Карта | `maps/*`, `tests/checks/map.py`, `sources/registry/map.csv`, `research/tasks/1e.md` | OSM-границы (`timurkanaz/Russia_geojson_OSM`, ODbL), mapshaper через npx с закреплённой версией | G5; `preview.png`; в отчёте — точный список субъектов без границ (для `on_map` в 1a) |
| **2a** Рынок | `data/staging/market.csv` (`mkt.*`, кроме `mkt.turnover`), `sources/registry/mkt.csv`, `sources/raw/mkt.*`, `methodology/market.md`, `research/tasks/2a.md` | каталог `mkt.*`, R0 | все `core` `mkt.*` по РФ за 2025 и 2025Q1–2026Q3 — значение или «нет данных:» с причиной; GTV Яндекса по кварталам 2025–2026Q3 |
| **2b** Участники | `data/staging/participants.csv` (`prt.*`, кроме `prt.aggregator_presence` и `prt.aggregator_share`), `sources/registry/prt.csv`, `methodology/participants.md`, `research/tasks/2b.md` | каталог `prt.*`, 1d | `core` `prt.*` по РФ и субъектам с данными; комиссии всех агрегаторов из 1d |
| **2c** Автопарк | `data/staging/fleet.csv` (`flt.*`, `ele.ev_share`), `sources/registry/flt.csv`, `sources/raw/flt.*`, `methodology/fleet.md`, `tests/checks/fleet.py`, `research/tasks/2c.md` | 1a, 1c; опись 89 региональных порталов | опись порталов в `research/tasks/2c.md` (89 строк: URL, доступ, формат); воронка I1 по РФ; марки/возраст по РФ; субъекты, где есть данные |
| **2d** Обновление | `data/staging/renewal.csv` (`ren.*`, `ele.ev_first_permits`, `ele.ev_sales_total`), `sources/registry/ren.csv`, `methodology/renewal.md`, `research/tasks/2d.md` | 1a, 1c | `core` `ren.*` по РФ за 2025 и кварталы 2026 или «нет данных:»; перечень локализации на даты обновлений |
| **2e** Экономика | `data/staging/economics.csv` (`eco.*`, кроме `eco.tco_*`, `eco.residual_value`, `eco.driver_income`; плюс `ele.charging_points`, `ele.ev_taxi_targets`), `sources/registry/eco.csv`, `methodology/economics.md`, `research/tasks/2e.md` | 1c (модели топ-10) | все входы TCO для топ-10 моделей и обеих позиций — значение или «нет данных:» |
| **2f** Регулирование | `data/staging/regulations.csv`, `data/staging/regulation.csv` (`reg.*`), `sources/registry/reg.csv`, `methodology/regulation.md`, `research/tasks/2f.md` | 1a | 116-ФЗ, 580-ФЗ, ПП 719 прочитаны по официальным текстам; `reg.localization_deadline_year` у всех 89 субъектов |
| **2x** Аудит | `research/audit_2026Q3/<блок>.md` | ветки 2a–2f | 10 % строк каждого блока сверены по ссылке; расхождения — заявки в ERRATA через интегратора |
| **3a** Объём рынка | `pipeline/models/market.py`, `data/staging/model_market.csv` (`mkt.turnover`, `prt.aggregator_share`), `methodology/market_size.md`, `sources/registry/msz.csv`, `tests/test_model_market.py`, `research/tasks/3a.md` | published после 2a/2b | MS1; ≥ 2 метода; диапазон min–max |
| **3b** TCO | `pipeline/models/tco.py`, `data/models/tco.yml`, `data/staging/model_tco.csv` (`eco.tco_*`, `eco.residual_value`, `eco.driver_income`), `methodology/tco.md`, `sources/registry/tco.csv`, `tests/test_model_tco.py`, `research/tasks/3b.md` | published после 2e, 1c | T1; ручной пересчёт одной модели в `tco.md` совпадает; обе позиции × топ-10 моделей |
| **3c** Прогноз | `pipeline/models/forecast.py`, `data/models/scenarios.yml`, `data/staging/model_forecast.csv` (`fct.*`), `methodology/forecast.md`, `sources/registry/fcs.csv`, `tests/test_model_forecast.py`, `research/tasks/3c.md` | published после 2c, 2d | F1, F2, I4 |
| **Ф4** Атлас | `pipeline/{build,atlas_data,synthetic}.py`, `templates/*`, `vendor/*`, `tests/checks/atlas.py`, `tests/test_build.py`, `sources/registry/atl.csv`, `research/tasks/F4.md`; job headless-проверки — заявка интегратору | Ф0, 1e (до 1e — заглушка карты из синтетики) | A1–A3, V1; `atlas-preview.html` собирается на `--synthetic` и на реальных published; все разделы §11.2 |
| **Ф5** Выпуск | `.github/workflows/release.yml`, `snapshots/2026Q3/*`, `atlas/atlas-2026Q3.html`, `research/release_2026Q3.md` (чек-лист, сверка 20 цифр); STATUS/STATE/ERRATA — через интегратора | всё выше | чек-лист PLAN Ф5; Release `v2026Q3` создан Actions (тег ставит владелец или Actions — прокси сессии запрещает запись тегов) |
| **Ф6** 2026Q4 | как Ф2/Ф3 по своим файлам + `snapshots/2026Q4/*`, `atlas/atlas-2026Q4.html`, `research/update_2026Q4.md` | Ф5, данные IV кв. | PLAN Ф6 |

Каждый indicator_id пишет ровно одна задача — та, в чьей строке он указан; не указанные явно показатели блока пишет задача блока (`mkt.*` — 2a, `prt.*` — 2b и т.д.). Показатели «на 1 000 жителей» и доли считает задача своего блока (`method_id` из `calc.md`).

### 14.3 Порядок
Ф0 (один агент) → параллельно 1a–1e, Ф4 (на синтетике) → 2a–2f (2c, 2d после слияния 1a и 1c) → `publish` интегратором → 2x и 3a–3c → `publish` → Ф4 на реальных данных → Ф5.

### 14.4 Отчёт задачи `research/tasks/<код>.md`
Первая строка после заголовка — «Задача завершена.» или «Задача не завершена.»; далее: что сделано, источники недоступные (URL + ошибка), пробелы «нет данных», заявки интегратору (новые показатели, правки чужих файлов, вопросы к контракту), как проверено, коммит.

---

## 15. Ограничения среды

- Облачная сеть пропускает github.com, raw.githubusercontent.com, npm, PyPI. Российские госсайты (Росстат, ЕМИСС, Минтранс, fedstat.ru, transport.mos.ru) из облака часто недоступны или закрыты robots; WebSearch/WebFetch могут работать — пробовать, фиксировать неудачу в отчёте задачи.
- Не обходить блокировки, капчи и robots; не использовать платные данные и подписки; не писать организациям (AGENTS §4).
- Не найдено — «нет данных» с причиной. Никогда не выдумывать числа, даты, ИНН, коды ОКТМО, координаты. Вторичный источник допустим с `primary=вторичный` и пониженной достоверностью.
- Репозиторий публичный: не класть чужие отчёты целиком, только числа с цитатой и ссылкой.
- `git push` может падать по сети — до 4 повторов с паузой; запись тегов из сессии запрещена прокси.
- Деплой, GitHub Pages, письма запрещены; публикация — только Release по Ф5.

---

## 16. Соответствие 24 показателей R0 каталогу

Ф0 переносит основное значение каждой строки R0 (столбец «Основная строка»). Числа из `notes` R0 («Доп.») переносят задачи Ф2 своего блока. `source_id` Ф0 заводит в `sources/registry/r0.csv` по URL R0.

| R0 | Основная строка: indicator_id · period · geo_code · dims | Доп. (задача) |
|---|---|---|
| N01 | `prt.carriers_records` · `2025` · RU | — |
| N02 | `flt.vehicle_records` · `2025` · RU | — |
| N03 | `prt.dispatch_services_records` · `2025` · RU | — |
| N04 | `prt.carriers_records` · `2025-12-31` · RU | 169 739 на `2024-12-31` (2b) |
| N05 | `flt.vehicles_permitted` · `2026-04` · RU | — |
| N06 | `flt.permits_active` · `2026-08` · RU (notes «около») | — |
| N07 | `flt.vehicles_by_powertrain` · `2026-08` · RU · `powertrain=bev` | по моделям → `flt.vehicles_by_model` (2c) |
| N08 | `flt.vehicles_by_year` · `2026-04` · RU · `year_band=2022-2026` | доли марок → `flt.new_vehicles_make_share` (2c) |
| N09 | `prt.carriers_by_form` · `2025` · RU · `legal_form=selfemployed` | — |
| N10 | `flt.fleet_external` · `2025` · RU · `org=meft` | марки — только после проверки базы (2c) |
| N11 | `mkt.turnover_external` · `2025` · RU · `org=obshchestvennyi-sovet-taksi` | 2024 (2a) |
| N12 | `mkt.turnover_external` · `2025` · RU · `org=businesstat` | 2021–2024 (2a) |
| N13 | `mkt.yandex_ridetech_gtv` · `2025` · WORLD | 2024; выручка, EBITDA (2a) |
| N14 | `mkt.yandex_ridetech_gtv` · `2026-01..2026-09` · WORLD | 2026Q3 476,8; 2025-01..2025-09; выручка, EBITDA, доля вне домашнего рынка (2a) |
| N15 | `mkt.avg_check` · `2025` · RU · `basis=bank_cards` | 2024; зима (2a) |
| N16 | `mkt.avg_check` · `2025-12..2026-02` · `RU-MOW`, `RU-SPE`, `RU-NVS.novosibirsk`, `RU-TA.kazan`, `RU-VGG.volgograd` · `basis=bank_cards` (5 строк) | — |
| N17 | `mkt.cost_structure` · `2025` · RU · `cost_item=…;org=obshchestvennyi-sovet-taksi` (статьи; оценка с min/max, где дан диапазон) | доли возраста → `flt.age_share`; простой → `mkt.idle_fleet_share`; занятые → `mkt.employment` (2a/2c) |
| N18 | `prt.aggregator_commission` · `2025` · RU · `aggregator=maxim;stat=avg` | `stat=min` 5 %; Яндекс «до 28 %» — `гипотеза` (2b; после 1d) |
| M01 | `mkt.trips_per_workday` · `2025` · RU-MOW | парк Москвы/МО → `flt.vehicles_regional_registry`; возраст; субсидия → `reg.subsidy_amount` (2a/2c/2f) |
| M02 | `mkt.passengers_per_day` · `2026-08` · RU-MOW | водители → `prt.drivers_admitted` (2b) |
| M03 | `mkt.trips` · `2025Q1` · RU-MOS | на линии, чек `basis=official`, реестр, перевозчики (2a/2b/2c) |
| S01 | `flt.vehicles_regional_registry` · `2026-08` · RU-SPE | перевозчики `2026-07-16`, поездки/неделю → `mkt.trips_per_day_avg` (расчёт), службы заказа (2a/2b) |
| R01 | `regulations.csv`: `fz-116-2025` · federal · RU · `localization`, `effective_from=2026-03-01` + строки переходных сроков | `reg.localization_deadline_year` по субъектам (2f) |

N16 и N18 ссылаются на коды городов/агрегаторов, которых до 1b/1d нет: Ф0 пишет их по формату §4.1/§4.3 (`maxim`), K4/K5 дают предупреждение до слияния справочников; 1d обязан использовать `aggregator_id=maxim`.
Коды N17 `cost_item`: топливо → `fuel`, обновление парка → `fleet_renewal`, ТО и ремонт → `maintenance`, труд → `labor`, ИТ → `it_commission`, путевые листы и осмотры → `medical_waybill`, страхование → `insurance`.
