"""pytest для сборки атласа (Ф4): сборка synthetic, режим реальных данных, A1–A3, V1.

Запуск:  uv run --with pytest --with playwright --with jinja2 --with pyyaml --with markdown-it-py pytest tests/test_build.py
A3 (headless Chromium) пропускается, если нет playwright или браузера. Браузер ищется в PLAYWRIGHT_BROWSERS_PATH и /opt/pw-browsers;
`playwright install` не запускается.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "checks"))

import atlas as checks  # noqa: E402  tests/checks/atlas.py
from pipeline import atlas_data, build as build_mod, synthetic  # noqa: E402

PERIOD = "2026Q3"


@pytest.fixture(scope="module")
def preview(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("atlas") / "atlas-preview.html"
    build_mod.build(PERIOD, out, synthetic=True, root=ROOT, git_commit="test123", built_at="2026-12-20T12:00:00Z")
    return out


def _payload(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="atlas-data">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))


def test_size_and_a1_a2(preview):
    errors: list[str] = []
    assert preview.stat().st_size <= 8 * 1024 * 1024
    checks.check_a1(preview, "atlas-preview.html", errors)
    checks.check_a2(preview, "atlas-preview.html", errors)
    assert errors == []


def test_a1_detects_violations(tmp_path):
    bad = tmp_path / "bad.html"
    bad.write_text('<html><script src="https://x/y.js"></script><script>fetch("/a")</script></html>', encoding="utf-8")
    errors: list[str] = []
    checks.check_a1(bad, "bad.html", errors)
    assert any("src" in e for e in errors) and any("fetch(" in e for e in errors)
    errors = []
    checks.check_a2(bad, "bad.html", errors)
    assert len(errors) == 4


def test_v1():
    errors: list[str] = []
    checks.check_v1(ROOT, errors)
    assert errors == []


def test_payload_contract(preview):
    p = _payload(preview.read_text(encoding="utf-8"))
    assert p["meta"]["synthetic"] is True and p["meta"]["default_period"] == PERIOD
    assert "2025" in p["meta"]["periods"] and PERIOD in p["meta"]["periods"] and "2025Q1" in p["meta"]["periods"]
    n = len(p["rows"]["i"])
    assert all(len(v) == n for v in p["rows"].values())
    assert len(p["geo"]["regions"]) == 89 and len(p["geo"]["cities"]) == 65
    assert sum(1 for r in p["geo"]["regions"] if not r["on_map"]) == 4
    assert len(p["indicators"]) == len(yaml.safe_load((ROOT / "data/indicators.yml").read_text(encoding="utf-8"))["indicators"])
    assert all(k in p["dict"] for k in ("indicator", "period", "geo", "dims", "unit", "kind", "confidence", "source", "method"))
    assert p["dict"]["dims"][0] == ""
    assert len(json.dumps(p, ensure_ascii=False, separators=(",", ":")).encode()) <= 3 * 1024 * 1024
    # оценки: min <= value <= max
    r = p["rows"]
    for k in range(n):
        if r["k"][k] == 2:
            assert r["lo"][k] <= r["v"][k] <= r["hi"][k]
    # есть пропуски и явные «нет данных»
    assert any(v is None for v in r["v"])
    assert p["errata"] and p["methodology"]


def test_real_mode_requires_files(tmp_path):
    with pytest.raises(SystemExit) as e:
        build_mod.build(PERIOD, tmp_path / "x.html", synthetic=False, root=tmp_path)
    assert "data/published/indicators.csv" in str(e.value)


def test_real_mode_roundtrip(tmp_path, preview):
    """Синтетика записывается в раскладку репозитория и собирается как «реальные» данные."""
    ds = synthetic.make_dataset(ROOT)
    synthetic.write_published(ds, tmp_path)
    for name in ("templates", "vendor"):
        os.symlink(ROOT / name, tmp_path / name)
    shutil.copy(ROOT / "ERRATA.md", tmp_path / "ERRATA.md")
    out = tmp_path / "atlas" / "atlas-test.html"
    build_mod.build(PERIOD, out, synthetic=False, root=tmp_path, git_commit="abc", built_at="2026-12-20T12:00:00Z")
    a, b = _payload(out.read_text(encoding="utf-8")), _payload(preview.read_text(encoding="utf-8"))
    assert a["meta"]["synthetic"] is False
    assert len(a["rows"]["i"]) == len(b["rows"]["i"])
    assert a["meta"]["periods"] == b["meta"]["periods"]
    assert len(a["geo"]["regions"]) == 89 and a["meta"]["unknown_sources"] == []


def test_bucket_and_periods():
    assert atlas_data.bucket("2025", "interval") == "2025"
    assert atlas_data.bucket("2025", "point") == "2025Q4"
    assert atlas_data.bucket("2026-08", "point") == "2026Q3"
    assert atlas_data.bucket("2026-09-30", "point") == "2026Q3"
    assert atlas_data.bucket("2026-01..2026-09", "interval") is None
    assert atlas_data.bucket("2026-08", "interval") is None


# ---------------------------------------------------------------- A3 (headless) ----------------------------------
def _chromium() -> str | None:
    cands = []
    for base in filter(None, [os.environ.get("PLAYWRIGHT_BROWSERS_PATH"), "/opt/pw-browsers", str(Path.home() / ".cache/ms-playwright")]):
        cands += glob.glob(f"{base}/chromium-*/chrome-linux*/chrome")
        cands += glob.glob(f"{base}/chromium_headless_shell-*/chrome-headless-shell-linux*/chrome-headless-shell")
    return cands[0] if cands else None


def test_a3_headless(preview):
    sync_api = pytest.importorskip("playwright.sync_api")
    exe = _chromium()
    requests: list[str] = []
    errors: list[str] = []
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else pw.chromium.launch(args=["--no-sandbox"])
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"нет Chromium: {e}")
        ctx = browser.new_context(viewport={"width": 1400, "height": 900})
        ctx.route(re.compile(r"^(?!file:|data:|blob:|about:).*"), lambda route: route.abort())  # сеть заблокирована
        page = ctx.new_page()
        page.on("request", lambda r: requests.append(r.url) if not r.url.startswith(("file:", "data:", "blob:")) else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(preview.as_uri())
        page.wait_for_function("window.__atlas && window.__atlas.tables.cities && window.__atlas.tables.cities.built")
        page.wait_for_timeout(500)
        assert errors == []
        assert requests == [], f"сетевые запросы: {requests}"

        # все разделы §11.2 есть и не пусты
        for sec in ["kpi", "map", "market", "regions", "cities", "aggregators", "fleet", "renewal", "economics",
                    "electrification", "regulation", "forecast", "methodology", "sources", "errata"]:
            assert page.locator(f"section#{sec}").count() == 1, sec
            assert page.locator(f"section#{sec}").inner_text().strip() != "", sec
        assert page.locator("#map-chart canvas").count() >= 1  # карта отрисована
        assert page.evaluate("window.__atlas.charts['map-chart'].getOption().series[0].data.length") > 5
        assert "СИНТЕТИЧЕСКИЕ ДАННЫЕ" in page.locator("#banner-synth").inner_text()
        assert page.locator("#kpi-body .kpi").count() >= 8
        assert page.locator("text=нет данных").count() > 0 and page.locator(".badge").count() > 10

        # смена периода < 0,5 с
        ms = page.evaluate("""() => { const s = document.getElementById('sel-period'); const t0 = performance.now();
            s.value = '2025Q3'; s.dispatchEvent(new Event('change')); return performance.now() - t0; }""")
        assert ms < 500, f"смена периода заняла {ms:.0f} мс"
        assert page.evaluate("window.__atlas.state.period") == "2025Q3"
        assert "period=2025Q3" in page.evaluate("location.hash")
        page.evaluate("document.getElementById('sel-period').value = '2026Q3'; document.getElementById('sel-period').dispatchEvent(new Event('change'))")

        # клик по региону фильтрует таблицу городов
        before = page.evaluate("window.__atlas.tables.cities.t.getDataCount('active')")
        assert before >= 60
        page.locator("#map-chart").scroll_into_view_if_needed()
        px = page.evaluate("""() => { const f = echarts.getMap('RU').geoJSON.features.find(f => f.properties.geo_code === 'RU-SVE');
            const pts = []; (function w(a){ if (typeof a[0] === 'number') pts.push(a); else a.forEach(w); })(f.geometry.coordinates);
            const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
            const c = window.__atlas.charts['map-chart'].convertToPixel({geoIndex: 0}, [(Math.min(...xs)+Math.max(...xs))/2, (Math.min(...ys)+Math.max(...ys))/2]);
            const r = document.getElementById('map-chart').getBoundingClientRect(); return [r.left + c[0], r.top + c[1]]; }""")
        page.mouse.click(px[0], px[1])
        page.wait_for_timeout(300)
        assert page.evaluate("window.__atlas.state.geo") == "RU-SVE"
        assert "geo=RU-SVE" in page.evaluate("location.hash")
        after = page.evaluate("window.__atlas.tables.cities.t.getDataCount('active')")
        assert 1 <= after < before
        assert after == len([c for c in page.evaluate("window.__atlas.cities") if c["region"] == "RU-SVE"])
        assert page.locator("#cities-table .tabulator-row").count() == after
        browser.close()


# ---------------------------------------------------------------- реальные данные репозитория (Ф4, дефекты 1–2) ----
@pytest.fixture(scope="module")
def real_preview(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("atlas-real") / "atlas-real.html"
    build_mod.build(PERIOD, out, synthetic=False, root=ROOT, git_commit="real123", built_at="2026-12-20T12:00:00Z")
    return out


def test_real_kpi_and_map_default(real_preview):
    """KPI берёт итог без разреза (или базовый сценарий), а не произвольный разрез; карта открывается на показателе с данными."""
    sync_api = pytest.importorskip("playwright.sync_api")
    exe = _chromium()
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else pw.chromium.launch(args=["--no-sandbox"])
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"нет Chromium: {e}")
        errors: list[str] = []
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(real_preview.as_uri())
        page.wait_for_function("window.__atlas && window.__atlas.tables.cities && window.__atlas.tables.cities.built")
        page.wait_for_timeout(300)
        assert errors == []
        tiles = {t["nm"]: t["text"] for t in page.evaluate(
            "Array.from(document.querySelectorAll('#kpi-body .kpi')).map(k => ({nm: k.querySelector('.nm').textContent, text: k.textContent}))")}
        demand = next(v for k, v in tiles.items() if k.startswith("Потребность в новых автомобилях"))
        assert "электро" not in demand and "базовый" in demand and "≈" in demand
        tco = next(v for k, v in tiles.items() if k.startswith("Совокупная стоимость владения на 1 км"))
        assert "есть только в разрезах" in tco and "Belgee" not in tco and "лизинге" not in tco
        # карта по умолчанию: показатель с наибольшим числом регионов, и оно > 0
        st = page.evaluate("window.__atlas.state")
        assert st["indAuto"] is True
        counts = page.evaluate("""() => Array.from(document.querySelectorAll('#sel-ind option')).map(o => [o.value, +o.textContent.match(/регионов: (\\d+)/)[1]])""")
        best = max(n for _, n in counts)
        assert best > 0 and dict(counts)[st["ind"]] == best
        assert "Регионов с данными: 0 " not in page.locator("#map-info").inner_text()
        # смена периода и адрес
        page.select_option("#sel-period", "2025Q3")
        page.wait_for_timeout(300)
        assert "period=2025Q3" in page.evaluate("location.hash") and errors == []
        browser.close()


def test_real_post_period_point_value_visible(real_preview):
    """Точечное значение, проверенное после конца P (<= дата среза), видно на 2026Q3 с пометкой «после конца периода» (CONTRACTS §3)."""
    sync_api = pytest.importorskip("playwright.sync_api")
    exe = _chromium()
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else pw.chromium.launch(args=["--no-sandbox"])
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"нет Chromium: {e}")
        errors: list[str] = []
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(real_preview.as_uri() + "#period=2026Q3&ind=reg.localization_deadline_year")
        page.wait_for_function("window.__atlas && window.__atlas.tables.cities && window.__atlas.tables.cities.built")
        page.wait_for_timeout(300)
        assert page.evaluate("window.__atlas.state.ind") == "reg.localization_deadline_year"
        info = page.locator("#map-info").inner_text()
        n_map = len(page.evaluate("window.__atlas.charts['map-chart'].getOption().series[0].data"))
        assert n_map > 0 and f"Регионов с данными: {n_map} " in info
        page.wait_for_function("window.__atlas.tables.regions && window.__atlas.tables.regions.built")
        page.wait_for_timeout(300)
        rows = page.locator("#regions-table .tabulator-row")
        assert rows.count() > 0
        assert page.locator("#regions-table .last.post").count() > 0
        assert "на 17.12.2026 (после конца периода)" in page.locator("#regions-table .last.post").first.inner_text()
        assert errors == []
        browser.close()
