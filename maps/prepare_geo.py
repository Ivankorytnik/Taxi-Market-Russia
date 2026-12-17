#!/usr/bin/env python3
"""Шаг сборки карты: сопоставление названий субъектов с geo_code (CONTRACTS §4.1)
и сдвиг антимеридиана (западные долготы +360). Только stdlib.

Использование: prepare_geo.py <вход.geojson> <выход.geojson>
Печатает список субъектов, которых нет в исходнике.
"""
import json
import sys

# название в исходнике (свойство region) -> geo_code (ISO 3166-2:RU или код проекта)
NAME_TO_CODE = {
    "Алтайский край": "RU-ALT", "Амурская обл.": "RU-AMU", "Архангельская обл.": "RU-ARK",
    "Астраханская обл.": "RU-AST", "Белгородская обл.": "RU-BEL", "Брянская обл.": "RU-BRY",
    "Владимирская обл.": "RU-VLA", "Волгоградская обл.": "RU-VGG", "Вологодская обл.": "RU-VLG",
    "Воронежская обл.": "RU-VOR", "Еврейская АО": "RU-YEV", "Забайкальский край": "RU-ZAB",
    "Ивановская обл.": "RU-IVA", "Иркутская обл.": "RU-IRK", "Кабардино-Балкарская Республика": "RU-KB",
    "Калининградская обл.": "RU-KGD", "Калужская обл.": "RU-KLU", "Камчатский край": "RU-KAM",
    "Карачаево-Черкесская Республика": "RU-KC", "Кемеровская обл. - Кузбасс": "RU-KEM",
    "Кировская обл.": "RU-KIR", "Костромская обл.": "RU-KOS", "Краснодарский край": "RU-KDA",
    "Красноярский край": "RU-KYA", "Курганская обл.": "RU-KGN", "Курская обл.": "RU-KRS",
    "Ленинградская обл.": "RU-LEN", "Липецкая обл.": "RU-LIP", "Магаданская обл.": "RU-MAG",
    "Московская обл.": "RU-MOS", "Мурманская обл.": "RU-MUR", "Ненецкий АО": "RU-NEN",
    "Нижегородская обл.": "RU-NIZ", "Новгородская обл.": "RU-NGR", "Новосибирская обл.": "RU-NVS",
    "Омская обл.": "RU-OMS", "Оренбургская обл.": "RU-ORE", "Орловская обл.": "RU-ORL",
    "Пензенская обл.": "RU-PNZ", "Пермский край": "RU-PER", "Приморский край": "RU-PRI",
    "Псковская обл.": "RU-PSK", "Республика Адыгея (Адыгея)": "RU-AD", "Республика Алтай": "RU-AL",
    "Республика Башкортостан": "RU-BA", "Республика Бурятия": "RU-BU", "Республика Дагестан": "RU-DA",
    "Республика Ингушетия": "RU-IN", "Республика Калмыкия": "RU-KL", "Республика Карелия": "RU-KR",
    "Республика Коми": "RU-KO", "Республика Крым": "RU-CR", "Республика Марий Эл": "RU-ME",
    "Республика Мордовия": "RU-MO", "Республика Саха (Якутия)": "RU-SA",
    "Республика Северная Осетия - Алания": "RU-SE", "Республика Татарстан (Татарстан)": "RU-TA",
    "Республика Тыва": "RU-TY", "Республика Хакасия": "RU-KK", "Ростовская обл.": "RU-ROS",
    "Рязанская обл.": "RU-RYA", "Самарская обл.": "RU-SAM", "Саратовская обл.": "RU-SAR",
    "Сахалинская обл.": "RU-SAK", "Свердловская обл.": "RU-SVE", "Смоленская обл.": "RU-SMO",
    "Ставропольский край": "RU-STA", "Тамбовская обл.": "RU-TAM", "Тверская обл.": "RU-TVE",
    "Томская обл.": "RU-TOM", "Тульская обл.": "RU-TUL", "Тюменская обл.": "RU-TYU",
    "Удмуртская Республика": "RU-UD", "Ульяновская обл.": "RU-ULY", "Хабаровский край": "RU-KHA",
    "Ханты-Мансийский АО - Югра": "RU-KHM", "Челябинская обл.": "RU-CHE", "Чеченская Республика": "RU-CE",
    "Чувашская Республика - Чувашия": "RU-CU", "Чукотский АО": "RU-CHU", "Ямало-Ненецкий АО": "RU-YAN",
    "Ярославская обл.": "RU-YAR", "г. Москва": "RU-MOW", "г. Санкт-Петербург": "RU-SPE",
    "город федерального значения Севастополь": "RU-SEV",
}

# все 89 кодов §4.1 (для списка отсутствующих)
ALL_CODES = {
    "Донецкая Народная Республика": "RU-DON", "Луганская Народная Республика": "RU-LUG",
    "Запорожская область": "RU-ZAP", "Херсонская область": "RU-KHE",
}


def shift(coords):
    if isinstance(coords[0], (int, float)):
        lon = coords[0]
        if lon < 0:
            lon += 360
        if 179.99 < lon < 180.01:  # края разреза по 180° в исходнике расходятся на ~5e-4°
            lon = 180.0
        return [lon, coords[1]]
    return [shift(c) for c in coords]


def main(src, dst):
    data = json.load(open(src, encoding="utf-8"))
    feats, seen = [], {}
    for f in data["features"]:
        name = f["properties"]["region"]
        code = NAME_TO_CODE.get(name)
        if code is None:
            sys.exit(f"нет сопоставления для «{name}»")
        if code in seen:
            sys.exit(f"дубль кода {code}")
        seen[code] = name
        g = f["geometry"]
        feats.append({"type": "Feature",
                      "properties": {"geo_code": code, "name_src": name},
                      "geometry": {"type": g["type"], "coordinates": shift(g["coordinates"])}})
    unused = set(NAME_TO_CODE) - {f["properties"]["region"] for f in data["features"]}
    feats.sort(key=lambda f: f["properties"]["geo_code"])
    json.dump({"type": "FeatureCollection", "features": feats}, open(dst, "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    print(f"объектов: {len(feats)}; неиспользованных сопоставлений: {len(unused)}", file=sys.stderr)
    print("нет в исходнике: " + ", ".join(f"{c} ({n})" for n, c in ALL_CODES.items() if c not in seen),
          file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
