"""G5: проверка maps/regions.topo.json (CONTRACTS §12). Только stdlib."""
import csv
import json
import pathlib

MAX_BYTES = 400 * 1024
LON_MIN, LON_MAX = 19.0, 191.0


def _lons(topo):
    t = topo.get("transform")
    out = []
    for arc in topo["arcs"]:
        x = 0
        for p in arc:
            if t:
                x += p[0]
                out.append(x * t["scale"][0] + t["translate"][0])
            else:
                out.append(p[0])
    return out


def run(root: pathlib.Path):
    errors, warnings = [], []
    path = root / "maps" / "regions.topo.json"
    if not path.is_file():
        return ["[G5] нет maps/regions.topo.json"], warnings
    size = path.stat().st_size
    if size > MAX_BYTES:
        errors.append(f"[G5] regions.topo.json {size} байт > {MAX_BYTES}")
    try:
        topo = json.loads(path.read_text(encoding="utf-8"))
        obj = next(iter(topo["objects"].values()))
        geoms = obj["geometries"]
    except (ValueError, KeyError, StopIteration) as e:
        return errors + [f"[G5] regions.topo.json не читается как TopoJSON: {e!r}"], warnings
    if len(geoms) != 85:
        errors.append(f"[G5] объектов {len(geoms)}, ожидается 85")
    codes = []
    for i, g in enumerate(geoms):
        c = (g.get("properties") or {}).get("geo_code")
        if not c:
            errors.append(f"[G5] объект {i}: нет свойства geo_code")
        else:
            codes.append(c)
    if len(set(codes)) != len(codes):
        errors.append("[G5] коды geo_code повторяются")
    lons = _lons(topo)
    if lons and (min(lons) < LON_MIN or max(lons) > LON_MAX):
        errors.append(f"[G5] долготы {min(lons):.2f}…{max(lons):.2f} вне [{LON_MIN}, {LON_MAX}]: антимеридиан не сдвинут")
    reg = root / "data" / "reference" / "regions.csv"
    if not reg.is_file():
        warnings.append("[G5] нет data/reference/regions.csv (задача 1a): сверка кодов с on_map=1 пропущена")
    else:
        with reg.open(encoding="utf-8", newline="") as f:
            on_map = {r["geo_code"] for r in csv.DictReader(f) if r.get("on_map") == "1"}
        if set(codes) != on_map:
            errors.append(f"[G5] коды карты ≠ on_map=1: только на карте {sorted(set(codes) - on_map)}, "
                          f"только в regions.csv {sorted(on_map - set(codes))}")
    return errors, warnings


if __name__ == "__main__":
    e, w = run(pathlib.Path(__file__).resolve().parents[2])
    for m in w + e:
        print(m)
    print("OK" if not e else f"ошибок: {len(e)}")
    raise SystemExit(1 if e else 0)
