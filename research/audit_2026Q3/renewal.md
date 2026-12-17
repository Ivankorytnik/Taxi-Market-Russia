# Аудит 2026Q3: renewal

Файл: `data/staging/renewal.csv`. Строк 41, со значением 10. Проверено 3 (случайно, seed 2026). Совпало 3, расхождений 0, не проверено 0.

| indicator_id | period | geo | dims | value | URL | вердикт | комментарий |
|---|---|---|---|---|---|---|---|
| ele.ev_sales_total | 2026Q1 | RU | org=autostat | 2272 автомобилей | https://runews24.ru/auto/10/04/2026/rossiyane-raskupili-elektrokaryi-liderom-stal-mestnyij-evolute-a-zeekr-i-avatr-vdrug-sdali-poziczii | совпадает | «реализовано 2272 «зелёных» машины — на 22,5% больше»; Автостат/ППК. Дата 09.04.2026 из notes на странице не подтверждалась отдельно. |
| ren.localization_list_makes | 2026-03-04 | RU | — | 6 марок | https://www.dp.ru/a/2026/03/05/minpromtorg-opublikoval-perechen | совпадает | 6 марок, 22 модели; в источнике марки перечислены (Lada, Sollers, Evolute, Voyah, Москвич, UMO), т.е. фраза notes «марки не перечислены» неточна — косметика. |
| ren.new_car_sales_total | 2025 | RU | org=minpromtorg | 1316789 автомобилей | https://www.interfax.ru/russia/1066407 | совпадает | «снизились на 15,2%, до 1 316 789 штук», Интерфакс 05.01.2026, Минпромторг/ЭПТС/ППК. |

## Строки «нет данных:» (обоснованность причины)

- `ele.ev_sales_total 2026Q2 RU`: Не удалось проверить: ren.tks-ev-h1-2026 не открывался; логика (kind=расчёт не допускается) верна.
- `ele.ev_first_permits 2025 RU`: Правдоподобна: www1.ru даёт только запас (~4000 ЭМ), потока допусков нет.
- `ren.renewal_rate 2025 RU`: Обоснована: зависит от отсутствующего ren.first_permit_new_vehicles.
