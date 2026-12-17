# Аудит 2026Q3: aggregators_presence

Файл: `data/staging/aggregators_presence.csv`. Строк 248, со значением 44. Проверено 4 (случайно, seed 2026). Совпало 4, расхождений 0, не проверено 0.

| indicator_id | period | geo | dims | value | URL | вердикт | комментарий |
|---|---|---|---|---|---|---|---|
| prt.aggregator_presence | 2026-12-17 | RU-KDA.sochi | aggregator=maxim | 1 (да) | https://apps.apple.com/ru/app/579985456 | совпадает | Город в списке описания приложения Maxim (App Store RU): «Смоленск, Сочи, Ставрополь» |
| prt.aggregator_presence | 2026-12-17 | RU-OMS.omsk | aggregator=maxim | 1 (да) | https://apps.apple.com/ru/app/579985456 | совпадает | Город в списке описания приложения Maxim (App Store RU): «Омск, Орел, Оренбург» |
| prt.aggregator_presence | 2026-12-17 | RU-SMO.smolensk | aggregator=maxim | 1 (да) | https://apps.apple.com/ru/app/579985456 | совпадает | Город в списке описания приложения Maxim (App Store RU): «Смоленск, Сочи, Ставрополь» |
| prt.aggregator_presence | 2026-12-17 | RU-SA.iakutsk | aggregator=maxim | 1 (да) | https://apps.apple.com/ru/app/579985456 | совпадает | Город в списке описания приложения Maxim (App Store RU): «Якутск, Ярославль» |

## Строки «нет данных:» (обоснованность причины)

- `RU-DA.makhachkala aggregator=indrive`: Обоснована: публичного списка городов нет (страница приложения без городов; New Retail — бизнес передан Drivee). Не перепроверялась.
- `RU-BA.ufa aggregator=didi`: Обоснована: Хабр/Интерфакс — закрытие 4 марта 2022 подтверждено; «37 городов» — на конец 2021. Поиск показал заголовок ComNews 02.03.2022 «Didi решил остаться» — перед закрытием 4 марта; влияние не оценено.
- `RU-TUL.tula aggregator=yandex`: Не удалось проверить: страница Яндекс Go не открывалась.
