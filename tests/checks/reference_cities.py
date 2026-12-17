"""G2: проверка data/reference/cities.csv (CONTRACTS.md §4.1, §8, §12)."""
import csv
import pathlib
import re

COLS = ['geo_code', 'name_ru', 'region_code', 'is_federal_city', 'oktmo', 'lat', 'lon',
        'population_2025', 'population_2026', 'pop_group', 'population_source_id', 'notes']
TR = {'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e', 'ж': 'zh', 'з': 'z',
      'и': 'i', 'й': 'i', 'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r',
      'с': 's', 'т': 't', 'у': 'u', 'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh',
      'щ': 'shch', 'ъ': 'ie', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'iu', 'я': 'ia', ' ': '-', '-': '-'}


def _slug(name):
    return ''.join(TR.get(c, '?') for c in name.lower())


def _group(thousand):
    if thousand >= 1000:
        return '1000+'
    if thousand >= 500:
        return '500-999'
    if thousand >= 400:
        return '400-499'
    return '300-399'


def _read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return list(csv.reader(f))


def run(root):
    root = pathlib.Path(root)
    errors, warnings = [], []
    path = root / 'data/reference/cities.csv'
    if not path.exists():
        return ['[G2] нет data/reference/cities.csv'], warnings
    rows = _read(path)
    if rows[0] != COLS:
        return [f'[G2] заголовок cities.csv не по §8: {rows[0]}'], warnings
    data = []
    for i, r in enumerate(rows[1:], 2):
        if len(r) != len(COLS):
            errors.append(f'[G2] cities.csv:{i}: {len(r)} столбцов вместо {len(COLS)}')
        else:
            data.append((i, dict(zip(COLS, r))))
    if len(data) != 65:
        errors.append(f'[G2] строк {len(data)}, ожидается 65')

    regions = None
    rpath = root / 'data/reference/regions.csv'
    if rpath.exists():
        rr = _read(rpath)
        regions = {r[0] for r in rr[1:] if r}
    else:
        warnings.append('[G2] regions.csv ещё нет — region_code проверен только по формату')

    sources = set()
    for p in (root / 'sources/registry').glob('*.csv'):
        sources |= {r[0] for r in _read(p)[1:] if r}

    seen = set()
    federal = set()
    for i, c in data:
        where = f'cities.csv:{i} ({c["name_ru"]})'
        g = c['geo_code']
        if g in seen:
            errors.append(f'[G2] {where}: дубль geo_code {g}')
        seen.add(g)
        rc = c['region_code']
        if not re.fullmatch(r'RU-[A-Z]{2,3}', rc):
            errors.append(f'[G2] {where}: формат region_code {rc!r}')
        if regions is not None and rc not in regions:
            errors.append(f'[G2] {where}: region_code {rc} нет в regions.csv')
        if not g.startswith(rc + '.'):
            errors.append(f'[G2] {where}: префикс geo_code не равен region_code')
        elif g[len(rc) + 1:] != _slug(c['name_ru']):
            errors.append(f'[G2] {where}: транслит {g[len(rc) + 1:]!r} ≠ ICAO {_slug(c["name_ru"])!r}')
        if c['is_federal_city'] not in ('0', '1'):
            errors.append(f'[G2] {where}: is_federal_city ∉ 0/1')
        elif c['is_federal_city'] == '1':
            federal.add(g)
            if rc not in ('RU-MOW', 'RU-SPE', 'RU-SEV'):
                errors.append(f'[G2] {where}: федеральный город с region_code {rc}')
        if c['oktmo'] and not re.fullmatch(r'\d{8}', c['oktmo']):
            errors.append(f'[G2] {where}: oktmo не 8 цифр')
        try:
            lat, lon = float(c['lat']), float(c['lon'])
            if not 41 <= lat <= 82:
                errors.append(f'[G2] {where}: lat {lat} вне 41–82')
            if not (19 <= lon <= 180 or -180 <= lon <= -168):
                errors.append(f'[G2] {where}: lon {lon} вне диапазона')
        except ValueError:
            errors.append(f'[G2] {where}: lat/lon не числа')
        pops = {}
        for k in ('population_2025', 'population_2026'):
            if c[k]:
                if not c[k].isdigit() or int(c[k]) == 0:
                    errors.append(f'[G2] {where}: {k} не целое положительное')
                else:
                    pops[k] = int(c[k])
        base = pops.get('population_2026', pops.get('population_2025'))
        if base is None:
            errors.append(f'[G2] {where}: нет населения')
        else:
            if base < 300000:
                errors.append(f'[G2] {where}: {base} < 300 тыс. (Д6)')
            if c['pop_group'] != _group(base / 1000):
                errors.append(f'[G2] {where}: pop_group {c["pop_group"]} ≠ {_group(base / 1000)} (Д6)')
        if c['population_2026'] == '' and 'нет данных' not in c['notes']:
            errors.append(f'[G2] {where}: пустое population_2026 без пометки «нет данных»')
        if c['population_source_id'] not in sources:
            errors.append(f'[G2] {where}: population_source_id {c["population_source_id"]!r} нет в реестре')

    # в данных нет кодов федеральных городов вида RU-MOW.moskva
    for d in ('data/staging', 'data/published'):
        for p in (root / d).glob('*.csv'):
            rows2 = _read(p)
            if not rows2 or 'geo_code' not in rows2[0]:
                continue
            ix = rows2[0].index('geo_code')
            for n, r in enumerate(rows2[1:], 2):
                if len(r) > ix and r[ix] in federal:
                    errors.append(f'[G2] {p.relative_to(root)}:{n}: код федерального города {r[ix]} (писать на код субъекта)')
    return errors, warnings


if __name__ == '__main__':
    import sys
    e, w = run(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.'))
    for m in w:
        print('ПРЕДУПРЕЖДЕНИЕ', m)
    for m in e:
        print('ОШИБКА', m)
    print('G2: ошибок', len(e))
    sys.exit(1 if e else 0)
