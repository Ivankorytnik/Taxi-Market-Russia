"""Модель прогноза до 2030 (задача 3c): `python -m pipeline model forecast` → data/staging/model_forecast.csv.

Входы: data/published/indicators.csv (факты), data/reference/regions.csv, data/models/scenarios.yml.
Методика — methodology/forecast.md. Детерминирована: повторный запуск даёт тот же файл.
"""
from __future__ import annotations

import copy
from datetime import date
from pathlib import Path

from pipeline import io, schema as S

AS_OF = "2026-12-17"
AGE_MAX = 14  # последний возраст включает «14 и старше»
SCEN = ["pess", "base", "opt"]
OWN_SOURCES = ["fcs.vedomosti-lokalizatsiya-2025-06-19", "fcs.dp-zakon-o-taksi-2025-08-18"]


# ── входы ────────────────────────────────────────────────────────────────────
def _latest(rows, iid, geo="RU", dims="", year_max=None):
    c = [r for r in rows if r["indicator_id"] == iid and r["geo_code"] == geo and r["dims"] == dims and r["value"] != ""]
    return sorted(c, key=lambda r: r["period"])[-1] if c else None


def _f(r, k="value"):
    return float(r[k]) if r and r.get(k, "") != "" else None


def load_inputs(root: Path) -> dict:
    _, rows = io.read_csv(root / "data/published/indicators.csv")
    fleet = _latest(rows, "flt.vehicles_permitted")
    age03 = _latest(rows, "flt.age_share", dims="age_band=0-3;org=obshchestvennyi-sovet-taksi")
    age5 = _latest(rows, "flt.age_share", dims="age_band=5+;org=obshchestvennyi-sovet-taksi")
    loc = _latest(rows, "flt.localized_share")
    ev = _latest(rows, "ele.ev_share")
    check = _latest(rows, "mkt.avg_check", dims="basis=bank_cards")
    turn = [r for r in rows if r["indicator_id"] == "mkt.turnover" and r["geo_code"] == "RU" and r["period"] == "2025"
            and r["dims"] == "" and r["value"]]
    ext = [r for r in rows if r["indicator_id"] == "mkt.turnover_external" and r["geo_code"] == "RU"
           and r["period"] == "2025" and r["value"]]
    need = dict(fleet=fleet, age03=age03, age5=age5, loc=loc, ev=ev, check=check)
    miss = [k for k, v in need.items() if v is None]
    if miss:
        raise SystemExit(f"forecast: нет входных данных в published/indicators.csv: {', '.join(miss)}")
    if turn:
        t = turn[0]
        t0, tmin, tmax = _f(t), _f(t, "value_min") or _f(t), _f(t, "value_max") or _f(t)
        tsrc, tnote = t["source_id"], "база 2025 — mkt.turnover (3a)"
    elif ext:
        vals = [float(r["value"]) for r in ext]
        t0, tmin, tmax = sum(vals) / len(vals), min(vals), max(vals)
        tsrc = ";".join(sorted({s for r in ext for s in r["source_id"].split(";") if s}))
        tnote = ("база 2025 — среднее внешних оценок mkt.turnover_external (mkt.turnover 3a в published нет), "
                 "допущение аналитика; диапазон — min–max внешних оценок")
    else:
        raise SystemExit("forecast: нет ни mkt.turnover, ни mkt.turnover_external за 2025")
    # сроки локализации и население по субъектам
    dl = {r["geo_code"]: int(float(r["value"])) for r in rows
          if r["indicator_id"] == "reg.localization_deadline_year" and r["value"]}
    _, regs = io.read_csv(root / "data/reference/regions.csv")
    pop = {}
    for r in regs:
        if r["geo_code"] in dl and r["population_2025"]:
            pop[dl[r["geo_code"]]] = pop.get(dl[r["geo_code"]], 0) + int(r["population_2025"])
    total = sum(pop.values())
    groups = {d: p / total for d, p in sorted(pop.items())}
    return dict(
        fleet0=_f(fleet), fleet_src=fleet["source_id"], fleet_period=fleet["period"],
        a03=_f(age03) / 100, a5=_f(age5) / 100, age_src=age03["source_id"],
        loc0=_f(loc), loc_src=loc["source_id"],
        ev0=_f(ev), ev_src=ev["source_id"],
        check0=_f(check), check_src=check["source_id"],
        turn0=t0, turn_min=tmin, turn_max=tmax, turn_src=tsrc, turn_note=tnote,
        groups=groups, dl_src=sorted({r["source_id"] for r in rows if r["indicator_id"] == "reg.localization_deadline_year"}),
        pop_src="rgn.wikipedia-pop-2025",
    )


# ── параметры ────────────────────────────────────────────────────────────────
def load_params(root: Path) -> dict:
    y = io.read_yaml(root / "data/models/scenarios.yml")
    p = {"years": list(range(y["base_year"] + 1, y["horizon"] + 1)), "sens": y["sensitivity"]}
    for c in y["constants"]:
        p[c["id"]] = c["value"]
    for par in y["parameters"]:
        p[par["id"]] = par["values"]
    return p


def hazard_profile(p) -> list[float]:
    h = []
    for a in range(AGE_MAX + 1):
        h.append(p["hazard_age_0_2"] if a <= 2 else p["hazard_age_3_4"] if a <= 4 else p["hazard_age_5_7"] if a <= 7
                 else p["hazard_age_8_9"] if a <= 9 else p["hazard_age_10_plus"])
    return h


def age_distribution(inp, tail_ratio) -> list[float]:
    a03, a5 = inp["a03"], inp["a5"]
    mid = 1 - a03 - a5
    dist = [a03 / 3] * 3 + [mid / 2] * 2
    w = [tail_ratio ** i for i in range(AGE_MAX - 5 + 1)]
    s = sum(w)
    dist += [a5 * x / s for x in w]
    return dist


# ── симуляция одного сценария ────────────────────────────────────────────────
def simulate(inp, p, scen, mod=None) -> dict:
    """mod — словарь отклонений чувствительности. Возвращает {год: метрики}."""
    m = {"fleet_rel": 0.0, "hazard": 1.0, "enf": 1.0, "growth_pp": 0.0, "tail": p["age_tail_ratio"],
         "loc0": inp["loc0"], "entry_pp": 0.0, "ev": 1.0, "check_pp": 0.0, "trips_pp": 0.0, "turn0": inp["turn0"]}
    m.update(mod or {})
    haz = hazard_profile(p)
    F0 = inp["fleet0"] * (1 + m["fleet_rel"])
    dist = age_distribution(inp, m["tail"])
    groups = {}
    for d, share in inp["groups"].items():
        N = [F0 * share * x for x in dist]
        loc_left = F0 * share * m["loc0"] / 100
        L = [0.0] * len(N)
        for a in range(len(N)):  # локализованные — самые молодые
            take = min(N[a], loc_left)
            L[a], loc_left = take, loc_left - take
        groups[d] = {"N": N, "L": L, "excess0": None}
    ev = inp["ev0"] / 100 * F0
    res = {2025: _snapshot(groups, ev, None, None, None)}
    trips0 = m["turn0"] / inp["check0"] * 1000  # млрд руб. / руб. → млн поездок
    res[2025].update(trips=trips0, turnover=m["turn0"])
    prevF, trips, check = F0, trips0, inp["check0"]
    for y in p["years"]:
        g = (p["fleet_growth"][scen][y] + m["growth_pp"]) / 100
        hm = p["hazard_multiplier"][scen][y] * m["hazard"]
        lam = min(1.0, max(0.0, (p["new_entry_localized_share"][scen][y] + m["entry_pp"]) / 100))
        enf = p["enforcement_rate"][scen][y] * m["enf"]
        nat = forced = entries = 0.0
        for d, st in groups.items():
            N, L = st["N"], st["L"]
            target = sum(N) * (1 + g)
            for a in range(len(N)):  # естественное выбытие по возрасту
                h = min(1.0, haz[a] * hm)
                nat += N[a] * h
                N[a] -= N[a] * h
                L[a] -= L[a] * h
            nl = sum(N) - sum(L)
            quota = p["localization_quota"] * target
            if y == d and st["excess0"] is None:
                st["excess0"] = max(0.0, nl - quota)
            if st["excess0"] is not None and y >= d:
                rm = min(enf * st["excess0"], max(0.0, nl - quota))
                if nl > 0 and rm > 0:
                    for a in range(len(N)):
                        nla = N[a] - L[a]
                        cut = rm * nla / nl
                        N[a] -= cut
                forced += rm
            n = max(0.0, target - sum(N))
            entries += n
            # старение: 14 — «14 и старше»
            N[:] = [n] + N[:AGE_MAX - 1] + [N[AGE_MAX - 1] + N[AGE_MAX]]
            L[:] = [n * lam] + L[:AGE_MAX - 1] + [L[AGE_MAX - 1] + L[AGE_MAX]]
        share_ev = p["ev_entry_share"][scen][y] * m["ev"] / 100
        ev = ev * (1 - haz[0] * hm) + entries * share_ev
        snap = _snapshot(groups, ev, nat + forced, entries, entries * share_ev)
        F = snap["fleet"]
        trips *= (F / prevF) * (1 + (p["trips_per_car_growth"][scen][y] + m["trips_pp"]) / 100)
        check *= 1 + (p["avg_check_growth"][scen][y] + m["check_pp"]) / 100
        snap.update(trips=trips, turnover=trips * check / 1000, natural=nat, forced=forced)
        res[y] = snap
        prevF = F
    return res


def _snapshot(groups, ev, retired, entries, ev_entries) -> dict:
    N = [sum(st["N"][a] for st in groups.values()) for a in range(AGE_MAX + 1)]
    L = sum(sum(st["L"]) for st in groups.values())
    F = sum(N)
    return dict(fleet=F, retirement=retired, demand=entries, demand_bev=ev_entries,
                localized=100 * L / F, ev_share=100 * ev / F, avg_age=sum((a + 0.5) * n for a, n in enumerate(N)) / F)


# ── чувствительность ─────────────────────────────────────────────────────────
def sensitivity_mods(p) -> list[dict]:
    s = p["sens"]
    mods = []
    for lo_hi in (0, 1):
        mods += [
            {"fleet_rel": s["base_fleet_rel"][lo_hi]}, {"hazard": s["hazard_scale"][lo_hi]},
            {"enf": s["enforcement_scale"][lo_hi]}, {"growth_pp": s["growth_shift_pp"][lo_hi]},
            {"tail": s["age_tail_ratio"][lo_hi]}, {"loc0": s["localized_share_2025"][lo_hi]},
            {"entry_pp": s["entry_localized_shift_pp"][lo_hi]}, {"ev": s["ev_entry_scale"][lo_hi]},
            {"check_pp": s["check_growth_shift_pp"][lo_hi]}, {"trips_pp": s["trips_growth_shift_pp"][lo_hi]},
        ]
    return mods


# ── вывод ────────────────────────────────────────────────────────────────────
def run(args=None) -> int:
    root = Path(getattr(args, "root", None) or io.repo_root())
    inp, p = load_inputs(root), load_params(root)
    cat = {c["id"]: c for c in io.read_json(root / "data/published/catalog.json")["indicators"]}
    results, ranges = {}, {}
    for sc in SCEN:
        central = simulate(inp, p, sc)
        runs = [central]
        for mod in sensitivity_mods(p):
            runs.append(simulate(inp, p, sc, mod))
        # диапазон оборота 2025: разброс внешних оценок
        for t0 in (inp["turn_min"], inp["turn_max"]):
            runs.append(simulate(inp, p, sc, {"turn0": t0}))
        results[sc], ranges[sc] = central, runs
    out = []
    srcs_common = [inp["fleet_src"], inp["age_src"], inp["loc_src"], inp["ev_src"], *inp["dl_src"], inp["pop_src"], *OWN_SOURCES]

    def src(*extra):
        seen, lst = set(), []
        for s in [x for e in (*extra, *srcs_common) for x in e.split(";") if x]:
            if s not in seen:
                seen.add(s)
                lst.append(s)
        return ";".join(lst)

    spec = [  # indicator, ключ метрики, метод, точность, период-тип, доп. источники
        ("fct.fleet", "fleet", "forecast.fleet-cohort", 0, True),
        ("fct.retirement", "retirement", "forecast.fleet-cohort", 0, False),
        ("fct.new_vehicle_demand", "demand", "forecast.fleet-cohort", 0, False),
        ("fct.localized_share", "localized", "forecast.localization", 2, True),
        ("fct.ev_share", "ev_share", "forecast.ev-stock", 3, True),
        ("fct.avg_age", "avg_age", "forecast.fleet-cohort", 2, True),
        ("fct.trips", "trips", "forecast.turnover", 0, False),
        ("fct.market_turnover", "turnover", "forecast.turnover", 1, False),
        ("fct.new_vehicle_demand", "demand_bev", "forecast.ev-stock", 0, False),
    ]
    for iid, key, method, nd, is_point in spec:
        unit = cat[iid]["unit"]
        for sc in SCEN:
            for y in [2025, *p["years"]]:
                if y == 2025 and key in ("retirement", "demand", "demand_bev"):
                    continue
                v = results[sc][y][key]
                vals = [r[y][key] for r in ranges[sc]]
                lo, hi = min(vals + [v]), max(vals + [v])
                if y == 2025 and key == "fleet":
                    v = inp["fleet0"]
                if y == 2025 and key == "ev_share":
                    v = inp["ev0"]
                if y == 2025 and key == "turnover":
                    v = inp["turn0"]
                lo, hi = min(lo, v), max(hi, v)
                v, lo, hi = (round(x, nd) for x in (v, lo, hi))
                if nd == 0:
                    v, lo, hi = int(v), int(lo), int(hi)
                dims = f"powertrain=bev;scenario={sc}" if key == "demand_bev" else f"scenario={sc}"
                notes = _notes(key, y, sc, inp)
                if lo == hi:
                    notes += " один метод."
                extra = {"fleet": inp["fleet_src"], "turnover": inp["turn_src"] + ";" + inp["check_src"],
                         "trips": inp["turn_src"] + ";" + inp["check_src"]}.get(key, "")
                out.append({
                    "indicator_id": iid, "period": str(y), "geo_code": "RU", "dims": dims,
                    "value": _fmt(v), "value_min": _fmt(lo), "value_max": _fmt(hi), "unit": unit, "kind": "оценка",
                    "confidence": "низкая", "method_id": method, "source_id": src(extra), "source_page": "",
                    "as_of": AS_OF, "notes": notes,
                })
    prev = {}
    for r in sorted(out, key=lambda r: (r["indicator_id"], r["dims"], r["period"])):
        k = (r["indicator_id"], r["dims"])
        if k in prev and prev[k] and abs(float(r["value"]) / prev[k] - 1) > 0.5:
            r["notes"] += " скачок проверен: следствие допущений сценария (малая база или срок локализации)."
        prev[k] = float(r["value"])
    out.sort(key=lambda r: (r["indicator_id"], r["geo_code"], r["period"], r["dims"]))
    io.write_csv(root / "data/staging/model_forecast.csv", S.INDICATOR_COLUMNS, out)
    _print_summary(results)
    return 0


def _fmt(x) -> str:
    return str(x) if isinstance(x, int) else f"{x:.4f}".rstrip("0").rstrip(".")


def _notes(key, y, sc, inp) -> str:
    base = {
        "fleet": "Конец года. Модель когорт; допущения — data/models/scenarios.yml (допущение аналитика).",
        "retirement": "Естественное выбытие по возрасту + принудительный вывод нелокализованных машин сверх квоты 25 %.",
        "demand": "Новые автомобили = прирост парка + выбытие (верхняя оценка: часть замен идёт за счёт б/у машин).",
        "demand_bev": "Электромобили среди новых машин (допущение ev_entry_share).",
        "localized": "Доля машин из перечня локализации на конец года.",
        "ev_share": "Доля bev в парке на конец года.",
        "avg_age": "Возраст = год − год выпуска + 0,5, парк на конец года.",
        "trips": "Поездки = оборот / средний чек (mkt.avg_check, банковские карты, 2025); база 2025 не наблюдается напрямую.",
        "turnover": "Текущие цены. " + inp["turn_note"] + ".",
    }[key]
    if y == 2025:
        extra = {"fleet": f" База 2025 = flt.vehicles_permitted {inp['fleet_period']} ({inp['fleet0']:.0f}) как ближайший факт; допущение: изменение до конца 2025 внутри диапазона.",
                 "ev_share": " База 2025 = ele.ev_share (2026-08).",
                 "localized": " База 2025 = flt.localized_share (оценка 2026-10, низкая достоверность) — допущение.",
                 "avg_age": " База 2025 — расчёт из flt.age_share (полосы 0–3, 5+) и допущений о распределении."
                 }.get(key, " База 2025 — расчёт модели на данных.")
        base += extra
    return base


def _print_summary(results) -> None:
    for sc in SCEN:
        print(f"[{sc}] год: парк / выбытие / новые авто / лок.% / ЭМ% / возраст")
        for y, r in results[sc].items():
            ret = "—" if r["retirement"] is None else f"{r['retirement']:,.0f}"
            dem = "—" if r["demand"] is None else f"{r['demand']:,.0f}"
            print(f"  {y}: {r['fleet']:,.0f} / {ret} / {dem} / {r['localized']:.1f} / {r['ev_share']:.2f} / {r['avg_age']:.2f}"
                  f" | оборот {r['turnover']:.0f}")
