# Аудит 2026Q3: market

Файл: `data/staging/market.csv`. Строк 112, со значением 59. Проверено 6 (случайно, seed 2026). Совпало 6, расхождений 0, не проверено 0.

| indicator_id | period | geo | dims | value | URL | вердикт | комментарий |
|---|---|---|---|---|---|---|---|
| mkt.cost_structure | 2025 | RU | cost_item=fleet_renewal;org=obshchestvennyi-sovet-taksi | 175.5 (146–205) млрд руб. | https://www.kommersant.ru/doc/8692246 | совпадает | Источник: «146–205 млрд руб. на обновление автопарка», оценка Общ. совета (И. Зарипова), 2025; value — середина; kind=оценка, confidence=низкая верны. |
| mkt.trips | 2025Q1 | RU-MOS | — | 48.7 млн поездок | https://riamo.ru/news/transport/chislo-poezdok-na-taksi-v-podmoskove-vyroslo-bolee-chem-na-6-v-2025-godu/ | совпадает | «около 48,7 млн поездок», янв–март 2025; 540 тыс./сутки, 65 тыс. машин, чек ~470 — как в notes. |
| mkt.yandex_ridetech_ebitda | 2026-01..2026-09 | WORLD | — | 101.8 млрд руб. | https://yandex.ru/company/news/29-10-2026-01 | совпадает | Таблица «Райдтех», 9 мес. 2026: скорр. EBITDA 101,8 (9М25: 77,2). |
| mkt.yandex_trips_outside_home_share | 2026Q1 | WORLD | — | 43 % | https://yastatic.net/s3/ir-docs/docs/2026/847f189a3b090d07d2c9125d942f2de2/1Q26_Press%20Release_RUS_189a.pdf | совпадает | с. 7: «Уже 43% поездок Такси приходится на заказы вне домашнего рынка», +5 п.п. г/г. |
| mkt.yandex_ridetech_gtv | 2025Q4 | WORLD | — | 440.8 млрд руб. с НДС | https://yastatic.net/s3/ir-docs/docs/2025/q4/fc756ee95baa6fa171ee77ac733d52be/4Q25_YDEX_Press_Release_RUS_77ac.pdf | совпадает | с. 7, таблица Райдтех, 4К25 = 440,8; сноска: «включая НДС». |
| mkt.avg_check | 2025-12..2026-02 | RU-VGG.volgograd | basis=bank_cards | 311 руб. | https://www.dp.ru/a/2026/02/01/v-peterburge-srednjaja-stoimost | совпадает | Волгоград, зима 2026: 311 руб. (Русский Стандарт). Часть страницы (последние 20 тыс. символов) не прочитана. |

## Строки «нет данных:» (обоснованность причины)

- `mkt.avg_check 2026Q3 RU basis=calc`: Обоснована: расчёт зависит от mkt.turnover (3a) и числа поездок, которых нет; логика верна, источников для сверки нет.
- `mkt.trips 2025 RU / 2025Q1 RU`: Правдоподобна: в выдаче поиска (РБК, Mail, Forbes) только оборот (+18%) и число перевозчиков, официального числа поездок по РФ в заголовках не видно (проверка поиском, страницы не открывались).
