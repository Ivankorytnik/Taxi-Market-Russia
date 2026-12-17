"""Сборка одного HTML-файла атласа (CONTRACTS.md §10.3, Ф4).

Запуск (через Ф0):  python -m pipeline build --period 2026Q3 --out atlas/atlas-2026Q3.html [--synthetic]
Напрямую:           python -m pipeline.build --period 2026Q3 --out atlas/atlas-preview.html --synthetic
"""
from __future__ import annotations

import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

from . import atlas_data

ROOT = Path(__file__).resolve().parent.parent
MAX_BYTES = 8 * 1024 * 1024


def _js_safe(text: str) -> str:
    return text.replace("</script", "<\\/script").replace("<!--", "<\\!--")


def _json_safe(obj) -> str:
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return s.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def _git_commit(root: Path) -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True,
                             timeout=10)
        return out.stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def build(period: str, out: Path, synthetic: bool = False, root: Path = ROOT, git_commit: str | None = None,
          built_at: str | None = None) -> Path:
    from jinja2 import Environment, FileSystemLoader  # noqa: PLC0415
    root = Path(root)
    topo_path = root / "maps" / "regions.topo.json"
    if synthetic:
        from . import synthetic as syn  # noqa: PLC0415
        real_topo = json.loads(topo_path.read_text(encoding="utf-8")) if topo_path.is_file() else None
        ds = syn.make_dataset(root, real_topo)
    else:
        ds = atlas_data.load_real(root)
    built_at = built_at or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = atlas_data.build_payload(ds, period, root, git_commit or _git_commit(root), built_at)

    def vend(rel):
        return (root / "vendor" / rel).read_text(encoding="utf-8")

    env = Environment(loader=FileSystemLoader(str(root / "templates")), autoescape=False,
                      keep_trailing_newline=True)
    html = env.get_template("atlas.html.j2").render(
        css=(root / "templates/atlas.css").read_text(encoding="utf-8"),
        tabulator_css=vend("tabulator/tabulator.min.css"),
        echarts_js=_js_safe(vend("echarts/echarts.custom.min.js")),
        tabulator_js=_js_safe(vend("tabulator/tabulator.min.js")),
        topojson_js=_js_safe(vend("topojson-client/topojson-client.min.js")),
        app_js=_js_safe((root / "templates/atlas.js").read_text(encoding="utf-8")),
        data_json=_json_safe(payload),
        map_json=_json_safe(ds["topo"]),
        title=f"Атлас рынка такси России {period}" + (" (синтетика)" if ds["synthetic"] else ""),
    )
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8", newline="\n")
    size = out.stat().st_size
    data_size = len(_json_safe(payload).encode())
    print(f"{out}: {size / 1048576:.2f} МБ (данные {data_size / 1048576:.2f} МБ, строк {len(payload['rows']['i'])})")
    if size > MAX_BYTES:
        raise SystemExit(f"Файл больше 8 МБ: {size} байт (A1)")
    return out


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("--period", required=True, help="квартал данных, например 2026Q3")
    p.add_argument("--out", required=True, help="выходной HTML")
    p.add_argument("--synthetic", action="store_true", help="синтетические данные (только для atlas-preview.html)")
    p.add_argument("--root", default=None, help="корень репозитория (по умолчанию — каталог пакета)")


def run(args) -> int:
    root = Path(getattr(args, "root", None) or ROOT)
    out = Path(args.out)
    if getattr(args, "synthetic", False) and out.name != "atlas-preview.html" and "preview" not in out.name \
            and "tmp" not in str(out.resolve()):
        raise SystemExit("--synthetic допустим только для atlas-preview.html (CONTRACTS.md §10.2)")
    build(args.period, out, bool(getattr(args, "synthetic", False)), root)
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m pipeline.build")
    add_arguments(p)
    return run(p.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
