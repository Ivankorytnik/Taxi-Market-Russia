# Аудит 2026Q3: economics

Файл: `data/staging/economics.csv`. Строк 37, со значением 16. Проверено 3 (случайно, seed 2026). Совпало 2, расхождений 1, не проверено 0.

| indicator_id | period | geo | dims | value | URL | вердикт | комментарий |
|---|---|---|---|---|---|---|---|
| ele.charging_points | 2025-10 | RU | — | 6500 станций | https://profile.ru/news/cars/v-rossii-vyrosla-set-zaryadnyh-stancij-dlya-elektromobilej-1779712/ | расхождение: атрибуция | Число «с 4,36 тыс. в 2022 до 6,5 тыс. к середине осени 2025» совпадает (13.11.2025). Но Автостат в статье указан лишь за региональный рейтинг, не за национальное число; в notes «Автостат через Профиль» неточно. |
| eco.car_price | 2026-01-01 | RU | make=lada;model=lada.largus | 1587000 руб. | https://www.kolesa.ru/news/avtovaz-perepisyvaet-cenniki-na-lady-ne-vse-modeli-podorozaiut | совпадает | «стартовая цена с 1 января 1 587 000 руб., −73 тыс. (−3,8%)». |
| eco.fuel_price | 2026-11-30 | RU | fuel=ai95 | 77.12 руб./л | https://ru.themoscowtimes.com/2026/12/09/rost-roznichnyh-cen-na-benzin-v-rf-uskorilsya-do-1-0-za-1-7-dek-rosstat-a813988 | совпадает | Аи-95: 77,86 на 07.12 (77,12 на 30.11); в данных верно взята неделя 2026-11-30. |

## Строки «нет данных:» (обоснованность причины)

- `eco.maintenance_cost 2026-12-17 RU powertrain=ice`: Правдоподобна: прейскурантная величина, готового источника не найдено; не перепроверялась.
- `eco.annual_mileage 2025 RU position=fleet_leasing`: Правдоподобна: поиск выдал пробег по типам кузова (auto.ru) и общие статьи, пробега именно такси не видно (заголовки).
- `eco.rent_price_daily 2026-12-17 RU vehicle_class=B`: Не удалось проверить: отдельной проверки не проводилось.
