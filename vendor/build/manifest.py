#!/usr/bin/env python3
"""Пересобирает vendor/manifest.json (sha256 файлов). Только stdlib. Запуск: python3 vendor/build/manifest.py"""
import hashlib
import json
from pathlib import Path

VENDOR = Path(__file__).resolve().parent.parent

LIBS = [
    {"name": "echarts", "version": "6.1.0", "license": "Apache-2.0",
     "source_url": "https://www.npmjs.com/package/echarts/v/6.1.0",
     "note": "выборочная сборка (vendor/build/echarts/entry.js)",
     "files": ["echarts/echarts.custom.min.js", "echarts/LICENSE", "echarts/NOTICE"]},
    {"name": "tabulator-tables", "version": "6.7.1", "license": "MIT",
     "source_url": "https://www.npmjs.com/package/tabulator-tables/v/6.7.1",
     "files": ["tabulator/tabulator.min.js", "tabulator/tabulator.min.css", "tabulator/LICENSE"]},
    {"name": "topojson-client", "version": "3.1.0", "license": "ISC",
     "source_url": "https://www.npmjs.com/package/topojson-client/v/3.1.0",
     "files": ["topojson-client/topojson-client.min.js", "topojson-client/LICENSE"]},
]

out = []
for lib in LIBS:
    files = [{"path": p, "sha256": hashlib.sha256((VENDOR / p).read_bytes()).hexdigest()} for p in lib["files"]]
    entry = {k: v for k, v in lib.items() if k != "files"}
    entry["files"] = files
    out.append(entry)
(VENDOR / "manifest.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("vendor/manifest.json обновлён")
