/* Атлас рынка такси России: клиентская часть (CONTRACTS.md §11). Без сети, без localStorage и cookies. */
(function () {
'use strict';
const $ = (s, el) => (el || document).querySelector(s);
const D = JSON.parse(document.getElementById('atlas-data').textContent);
const TOPO = JSON.parse(document.getElementById('atlas-map').textContent);
const R = D.rows, N = R.i.length, META = D.meta;
const DP = D.dict.period, DG = D.dict.geo, DD = D.dict.dims, DS = D.dict.source, DM = D.dict.method;
const IND = D.indicators, indById = {};
IND.forEach((x, i) => { x.idx = i; indById[x.id] = x; });
const KIND = ['Ф', 'Р', 'О', 'Г'], KIND_FULL = D.dict.kind, CONF = D.dict.confidence;
const SECTIONS = [['kpi', 'Ключевые'], ['map', 'Карта'], ['market', 'Рынок'], ['regions', 'Регионы'], ['cities', 'Города'],
  ['aggregators', 'Агрегаторы'], ['fleet', 'Автопарк'], ['renewal', 'Обновление'], ['economics', 'Экономика и TCO'],
  ['electrification', 'Электрификация'], ['regulation', 'Регулирование'], ['forecast', 'Прогнозы'],
  ['methodology', 'Методология'], ['sources', 'Источники'], ['errata', 'Исправления']];
const DIM_RU = { fleet_leasing: 'таксопарк в лизинге', selfemployed: 'самозанятый', base: 'базовый', pess: 'пессимистичный',
  opt: 'оптимистичный', ice: 'ДВС', hev: 'гибрид', bev: 'электро', cng: 'газ', phev: 'подзаряжаемый гибрид', erev: 'EREV',
  fuel: 'топливо', depreciation: 'амортизация', leasing_interest: 'проценты по лизингу', insurance: 'страхование',
  maintenance: 'обслуживание', tires: 'шины', labor: 'оплата труда', other: 'прочее', energy: 'энергия',
  permits: 'по разрешениям', trips: 'по поездкам', official: 'официальная', avg: 'среднее', median: 'медиана' };

Object.assign(DIM_RU, { bank_cards: 'по банковским картам', calc: 'расчёт', gtv: 'по GTV', turnover: 'по обороту', records: 'по записям',
  permits: 'по разрешениям', vehicles: 'по автомобилям', ie: 'ИП', legal: 'юрлицо', individuals: 'физлица', min: 'минимум', max: 'максимум',
  medical_waybill: 'предрейсовый осмотр', it_commission: 'IT-комиссия', parking: 'парковка', taxes: 'налоги', fleet_renewal: 'обновление парка',
  lpg: 'пропан', ai92: 'АИ-92', ai95: 'АИ-95', dt: 'дизель', home: 'домашняя зарядка', fast_charge: 'быстрая зарядка', ac: 'AC', dc: 'DC',
  passenger_cars: 'легковые', taxi: 'такси', ev: 'электромобили', leasing: 'лизинг', selfemployed: 'самозанятый' });
const ORG_RU = { autostat: 'Автостат', meft: 'МЭФТ', 'obshchestvennyi-sovet-taksi': 'Общественный совет по такси', businesstat: 'Businesstat',
  raex: 'RAEX', 'bank-russkii-standart': 'Банк Русский Стандарт', sberindex: 'СберИндекс', mintrans: 'Минтранс', minpromtorg: 'Минпромторг',
  rosstat: 'Росстат', yandex: 'Яндекс', maxim: 'Максим', mos: 'Правительство Москвы' };
// ---------- справочники ----------
const regions = D.geo.regions, cities = D.geo.cities;
const regByCode = {}; regions.forEach(r => { regByCode[r.code] = r; });
const cityByCode = {}; cities.forEach(c => { cityByCode[c.code] = c; });
const fdByCode = {}; D.geo.fd.forEach(f => { fdByCode[f.code] = f; });
const aggName = {}; D.reference.aggregators.forEach(a => { aggName[a.id] = a.name; });
const modelInfo = {}; D.reference.vehicles.forEach(v => { modelInfo[v.id] = v; });
const makeName = {}; D.reference.vehicles.forEach(v => { makeName[v.make] = v.make_name || v.make; });
const gIndex = {}; DG.forEach((g, i) => { gIndex[g] = i; });
const pIndex = {}; DP.forEach((p, i) => { pIndex[p] = i; });
const dIndex = {}; DD.forEach((d, i) => { dIndex[d] = i; });
const srcById = {}; D.sources.forEach(s => { srcById[s.id] = s; });

function geoName(c) {
  if (c === 'RU') return 'Россия'; if (c === 'WORLD') return 'Весь мир (все рынки компании)';
  if (regByCode[c]) return regByCode[c].name; if (cityByCode[c]) return cityByCode[c].name;
  if (fdByCode[c]) return fdByCode[c].name; return c;
}
function levelOf(c) {
  if (c === 'RU') return 'country'; if (c === 'WORLD') return 'world'; if (c.startsWith('FD-')) return 'fd';
  return c.indexOf('.') >= 0 ? 'city' : 'region';
}
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// ---------- периоды ----------
function lastDay(y, m) { return new Date(Date.UTC(y, m, 0)).getUTCDate(); }
function pEnd(p) {
  let m;
  if ((m = /^(\d{4})Q([1-4])$/.exec(p))) { const mo = +m[2] * 3; return `${m[1]}-${String(mo).padStart(2, '0')}-${lastDay(+m[1], mo)}`; }
  if (/^\d{4}$/.test(p)) return p + '-12-31';
  if (/^\d{4}-\d{2}-\d{2}$/.test(p)) return p;
  if ((m = /^(\d{4})-(\d{2})\.\.(\d{4})-(\d{2})$/.exec(p))) return `${m[3]}-${m[4]}-${lastDay(+m[3], +m[4])}`;
  if ((m = /^(\d{4})-(\d{2})$/.exec(p))) return `${m[1]}-${m[2]}-${lastDay(+m[1], +m[2])}`;
  return p;
}
const PEND = DP.map(pEnd);
function prevYear(p) { return p.replace(/^\d{4}/, y => String(+y - 1)); }
function pLabel(p) {
  let m;
  if ((m = /^(\d{4})Q([1-4])$/.exec(p))) return ['I', 'II', 'III', 'IV'][+m[2] - 1] + ' кв. ' + m[1];
  if (/^\d{4}$/.test(p)) return p + ' год';
  return p;
}
function effP(ind, P) {
  if (/Q/.test(P) && ind.period_type === 'interval' && ind.periodicity.indexOf('quarter') < 0 && ind.periodicity.indexOf('year') >= 0) return P.slice(0, 4);
  return P;
}

// ---------- индексы строк ----------
const series = new Map();      // i|g|d -> [row...] по дате конца
const dimsOfIG = new Map();    // i|g -> Map(d -> count)
const geosOfI = new Map();     // i -> Set(g)
const dimsCountI = new Map();  // i -> Map(d->count)
for (let r = 0; r < N; r++) {
  const k = R.i[r] + '|' + R.g[r] + '|' + R.d[r];
  let a = series.get(k); if (!a) { a = []; series.set(k, a); } a.push(r);
  const k2 = R.i[r] + '|' + R.g[r];
  let m = dimsOfIG.get(k2); if (!m) { m = new Map(); dimsOfIG.set(k2, m); } m.set(R.d[r], (m.get(R.d[r]) || 0) + 1);
  let s = geosOfI.get(R.i[r]); if (!s) { s = new Set(); geosOfI.set(R.i[r], s); } s.add(R.g[r]);
  let c = dimsCountI.get(R.i[r]); if (!c) { c = new Map(); dimsCountI.set(R.i[r], c); } c.set(R.d[r], (c.get(R.d[r]) || 0) + 1);
}
series.forEach(a => a.sort((x, y) => (PEND[R.p[x]] < PEND[R.p[y]] ? -1 : PEND[R.p[x]] > PEND[R.p[y]] ? 1 : R.p[x] - R.p[y])));

const defDimsCache = {};
function defDims(ind) {   // индекс dims по умолчанию для показателя
  if (ind.idx in defDimsCache) return defDimsCache[ind.idx];
  // §3/§11: значение показателя без разреза (пустой dims); для сценариев — базовый сценарий без прочих разрезов;
  // иначе null: показатель есть только в разрезах, произвольный разрез вместо итога не подставляется.
  const c = dimsCountI.get(ind.idx); let best = null;
  if (c) {
    if (c.has(0)) best = 0;
    else if (dIndex['scenario=base'] != null && c.has(dIndex['scenario=base'])) best = dIndex['scenario=base'];
  }
  return (defDimsCache[ind.idx] = best);
}
function onlyInDims(ind) { return dimsCountI.has(ind.idx) && defDims(ind) == null; }
function secName(ind) { const s = SECTIONS.find(x => x[0] === ind.section); return s ? s[1] : ind.section; }
function onlyDimsHTML(ind) {
  return 'есть только в разрезах (см. раздел <a href="#" class="seclink" data-sec="' + esc(ind.section) + '">«' + esc(secName(ind)) + '»</a>)';
}
function bucketMatch(b, P) { return b != null && (P.length === 4 ? b.slice(0, 4) === P : b === P); }
// дата среза выпуска: «последнее известное» точечных показателей ищется до неё (CONTRACTS §3)
const CUTOFF = META.cutoff || META.data_as_of || '';
function fmtDate(p) {
  let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(p || '');
  if (m) return m[3] + '.' + m[2] + '.' + m[1];
  m = /^(\d{4})-(\d{2})$/.exec(p || '');
  return m ? m[2] + '.' + m[1] : (p || '');
}
function isPost(ind, r, P) { return r != null && ind.period_type === 'point' && PEND[R.p[r]] > pEnd(P); }
function postNote(r) { return 'на ' + fmtDate(DP[R.p[r]]) + ' (после конца периода)'; }
// последняя строка со значением после конца P, но не позже даты среза выпуска; только если она новее любой строки до P
function postRow(ind, g, d, P) {
  const a = series.get(ind.idx + '|' + g + '|' + d); if (!a || !CUTOFF) return null;
  // только для периода выпуска и позже: прошлым периодам значения «из будущего» не подставляются (решение интегратора)
  if (pEnd(P) < pEnd(META.default_period)) return null;
  const end = pEnd(P);
  for (let j = a.length - 1; j >= 0; j--) {
    if (R.v[a[j]] == null) continue;
    const e = PEND[R.p[a[j]]];
    if (e <= end) return null;
    if (e <= CUTOFF) return a[j];
  }
  return null;
}
function rowFor(ind, g, d, P, noPost) {
  if (g == null || d == null) return null;
  const a = series.get(ind.idx + '|' + g + '|' + d); if (!a) return null;
  if (ind.period_type === 'interval') {
    for (let j = 0; j < a.length; j++) if (DP[R.p[a[j]]] === P) return a[j];
    return null;
  }
  let best = null;
  for (let j = 0; j < a.length; j++) if (bucketMatch(R.b[a[j]], P)) { if (R.v[a[j]] != null || best == null) best = a[j]; }
  if (!noPost && (best == null || R.v[best] == null)) { const pr = postRow(ind, g, d, P); if (pr != null) return pr; }
  return best;
}
function lastKnown(ind, g, d, P) {
  const a = series.get(ind.idx + '|' + g + '|' + d); if (!a) return null;
  const end = pEnd(P);
  for (let j = a.length - 1; j >= 0; j--) if (R.v[a[j]] != null && PEND[R.p[a[j]]] <= end) return a[j];
  return null;
}
function getRow(ind, code, d, P, noPost) {
  const eP = effP(ind, P);
  return rowFor(ind, gIndex[code], d == null ? defDims(ind) : d, eP, noPost);
}
function hasAny(ind, code, P) {
  const m = dimsOfIG.get(ind.idx + '|' + gIndex[code]); if (!m) return false;
  const eP = effP(ind, P); let ok = false;
  m.forEach((n, d) => { if (!ok) { const r = rowFor(ind, gIndex[code], d, eP); if (r != null && R.v[r] != null) ok = true; } });
  return ok;
}
function geoFor(ind, g) {
  const lvl = levelOf(g), L = ind.geo_levels;
  if (L.indexOf(lvl) >= 0) return g;
  if (lvl === 'city' && L.indexOf('region') >= 0) return cityByCode[g] ? cityByCode[g].region : g;
  if (L.indexOf('country') >= 0) return 'RU';
  if (L.indexOf('world') >= 0) return 'WORLD';
  return g;
}
function yoyPct(ind, code, d, P) {
  const r = getRow(ind, code, d, P, true), rp = getRow(ind, code, d, prevYear(effP(ind, P)), true);
  if (r == null || rp == null || R.v[r] == null || R.v[rp] == null || R.v[rp] === 0) return null;
  return (R.v[r] / R.v[rp] - 1) * 100;
}

// ---------- форматирование ----------
const nf = {};
function fmt(v, maxFrac) {
  if (v == null || isNaN(v)) return '';
  if (maxFrac == null) { const a = Math.abs(v); maxFrac = a >= 1000 ? 0 : a >= 10 ? 1 : 2; }
  return (nf[maxFrac] || (nf[maxFrac] = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: maxFrac }))).format(v);
}
function noDataReason(r) { const n = R.n[r] || ''; return /^нет данных:/.test(n) ? n.replace(/^нет данных:\s*/, '') : ''; }
function numHTML(r, opts) {
  opts = opts || {};
  if (r == null) return '<span class="nd">нет данных</span>' + (opts.last || '');
  const v = R.v[r];
  if (v == null) { const why = noDataReason(r); return '<span class="nd" title="' + esc(why) + '">нет данных</span>' + (opts.last || ''); }
  const k = R.k[r], low = R.c[r] === 2 ? ' low' : '';
  const txt = fmt(v), badge = k == null ? '' : '<span class="badge k' + k + '" title="' + KIND_FULL[k] + '">' + KIND[k] + '</span>';
  let body;
  if (k === 2) {
    const lo = R.lo[r], hi = R.hi[r];
    body = '≈ ' + txt + (lo != null && hi != null ? '<span class="rng">(' + fmt(lo) + '–' + fmt(hi) + ')</span>' : '');
  } else if (k === 3) body = '<i class="hyp">' + txt + '</i> <span class="rng">не подтверждено</span>';
  else body = txt;
  const post = opts.P && isPost(IND[R.i[r]], r, opts.P) ? ' <span class="last post" title="' + esc(postNote(r)) + '">' + esc(postNote(r)) + '</span>' : '';
  return '<span class="v' + low + '" data-r="' + r + '">' + body + '</span>' + badge + post;
}
function noDataWithLast(ind, code, d, P) {
  const lr = lastKnown(ind, gIndex[code], d == null ? defDims(ind) : d, effP(ind, P));
  if (lr == null) return '';
  return ' <span class="last">последнее известное: ' + esc(fmtDate(DP[R.p[lr]])) + ' — ' + fmt(R.v[lr]) + '</span>';
}
function cellFor(ind, code, d, P) {
  const r = getRow(ind, code, d, P);
  const dd = d == null ? defDims(ind) : d;
  if (r == null || R.v[r] == null) return numHTML(r, { last: ind.period_type === 'point' ? noDataWithLast(ind, code, dd, P) : '' });
  return numHTML(r, { P: effP(ind, P) });
}
function yoyHTML(p) {
  if (p == null) return '<span class="nd">г/г: нет данных</span>';
  return '<span class="' + (p >= 0 ? 'up' : 'down') + '">' + (p >= 0 ? '+' : '') + fmt(p, 1) + ' % г/г</span>';
}
function dimLabel(dstr) {
  if (!dstr) return '';
  const o = {}; dstr.split(';').forEach(kv => { const i = kv.indexOf('='); o[kv.slice(0, i)] = kv.slice(i + 1); });
  const out = [];
  Object.keys(o).forEach(k => {
    const v = o[k];
    if (k === 'make') { if (o.model) return; out.push(makeName[v] || v); }
    else if (k === 'model') out.push(modelInfo[v] ? (modelInfo[v].make_name + ' ' + modelInfo[v].name) : v);
    else if (k === 'aggregator') out.push(aggName[v] || v);
    else if (k === 'org') out.push('источник: ' + (ORG_RU[v] || v));
    else if (k === 'age_band') out.push('возраст ' + v.replace('-', '–') + (v.slice(-1) === '+' ? ' лет' : ' лет'));
    else if (k === 'year_band') out.push('выпуск ' + v.replace('-', '–'));
    else if (k === 'vehicle_class') out.push('класс ' + v);
    else if (k === 'stat') out.push(DIM_RU[v] || v);
    else out.push(DIM_RU[v] || v);
  });
  return out.join(', ');
}
function dimsObj(dstr) { const o = {}; if (dstr) dstr.split(';').forEach(kv => { const i = kv.indexOf('='); o[kv.slice(0, i)] = kv.slice(i + 1); }); return o; }

// всплывающая подсказка у числа и переход к источнику
function rowTip(r) {
  const ind = IND[R.i[r]], per = DP[R.p[r]], g = DG[R.g[r]];
  const k = R.k[r], c = R.c[r];
  const srcs = R.s[r].map(i => DS[i]).join('; ');
  let t = ind.name_ru + '\n' + pLabel(per) + ' · ' + geoName(g);
  if (R.d[r]) t += ' · ' + dimLabel(DD[R.d[r]]);
  t += '\nтип: ' + (k == null ? '—' : KIND_FULL[k]) + (c == null ? '' : ', достоверность: ' + CONF[c]);
  if (c === 2) t += ' (низкая достоверность)';
  if (R.m[r] != null) t += '\nметод: ' + DM[R.m[r]];
  t += '\nисточник: ' + srcs + (R.pg[r] ? ', ' + R.pg[r] : '');
  if (R.n[r]) t += '\n' + R.n[r];
  if (ind.period_type === 'point' && PEND[R.p[r]] > pEnd(effP(ind, state.period)) && PEND[R.p[r]] <= CUTOFF) t += '\nзначение ' + postNote(r);
  return t;
}
document.addEventListener('mouseover', e => {
  const el = e.target.closest && e.target.closest('.v[data-r]');
  if (el && !el.title) el.title = rowTip(+el.dataset.r);
});
function gotoSource(id) {
  const el = document.getElementById('src-' + id); if (!el) return;
  el.scrollIntoView({ block: 'center' });
  el.classList.add('src-hl'); setTimeout(() => el.classList.remove('src-hl'), 1800);
}
document.addEventListener('click', e => {
  const el = e.target.closest && e.target.closest('.v[data-r]');
  if (el) { const s = R.s[+el.dataset.r]; if (s.length) gotoSource(DS[s[0]]); }
});

// ---------- состояние и адрес ----------
const mapInds = IND.filter(i => i.map && geosOfI.has(i.idx));
const mapIndsAll = IND.filter(i => i.map);
const state = { period: META.default_period, geo: 'RU', ind: null, indAuto: true, sec: null, mode: 'abs', cities: false };
// число регионов на карте со значением за период P (правило §3); второе число — с учётом «последнего известного»
function regCount(ind, P) {
  let n = 0, nl = 0; const d = defDims(ind), eP = effP(ind, P);
  regions.forEach(rg => {
    if (!rg.on_map || d == null) return;
    const r = rowFor(ind, gIndex[rg.code], d, eP);
    if (r != null && R.v[r] != null) n++;
    else if (ind.period_type === 'point' && lastKnown(ind, gIndex[rg.code], d, eP) != null) nl++;
  });
  return { n, nl };
}
function pickDefaultInd() {
  let best = null, bs = -1;
  mapIndsAll.forEach(i => { const c = regCount(i, state.period), sc = c.n * 1000 + c.nl; if (sc > bs) { bs = sc; best = i; } });
  return (best || IND[0]).id;
}
function readHash() {
  const q = new URLSearchParams(location.hash.replace(/^#/, ''));
  const p = q.get('period'); state.period = p && META.periods.indexOf(p) >= 0 ? p : META.default_period;
  const g = q.get('geo'); state.geo = g && (g === 'RU' || g === 'WORLD' || regByCode[g] || cityByCode[g] || fdByCode[g]) ? g : 'RU';
  const i = q.get('ind');
  if (i && indById[i]) { state.ind = i; state.indAuto = false; }
  else if (state.indAuto || !state.ind || !indById[state.ind]) { state.ind = pickDefaultInd(); state.indAuto = true; }
  state.sec = q.get('sec') || null;
}
function writeHash() {
  const q = new URLSearchParams(); q.set('period', state.period); q.set('geo', state.geo); q.set('ind', state.ind);
  if (state.sec) q.set('sec', state.sec);
  history.replaceState(null, '', '#' + q.toString());
}

// ---------- графики ----------
const charts = {};
function chart(id, opt) {
  const el = document.getElementById(id); if (!el) return null;
  let c = charts[id];
  if (!c || c.isDisposed()) { c = charts[id] = echarts.init(el, null, { renderer: 'canvas' }); }
  opt.animation = false; opt.textStyle = { fontFamily: 'system-ui,sans-serif' };
  if (opt.xAxis && !(opt.series || []).some(s => (s.data || []).some(v => v != null))) {
    opt = { animation: false, title: [opt.title || { text: '' }, { text: 'нет данных', left: 'center', top: 'middle', textStyle: { color: '#9a9aa0', fontSize: 18, fontWeight: 'normal' } }] };
  }
  c.setOption(opt, true); return c;
}
function periodsQ() {   // непрерывный ряд кварталов от первого явно заданного квартала в данных до периода сборки
  const ex = DP.filter(p => /^\d{4}Q[1-4]$/.test(p)).sort(); if (!ex.length) return META.periods.filter(p => /Q/.test(p));
  const out = []; let y = +ex[0].slice(0, 4), q = +ex[0][5]; const last = META.default_period;
  while (/Q/.test(last) && (y + 'Q' + q) <= last && out.length < 40) { out.push(y + 'Q' + q); if (++q > 4) { q = 1; y++; } }
  return out;
}
function seriesQ(ind, code, d, qs) {
  return qs.map(q => { const r = getRow(ind, code, d, q, true); return r == null || R.v[r] == null ? null : r; });
}
const PAL = ['#2a6fb0', '#e07b00', '#2e7d32', '#8e24aa', '#c62828', '#00838f', '#6d4c41', '#546e7a'];
function lineOpt(defs, qs, unit, titleText) {
  // defs: [{name, ind, geo, d}]
  const ser = [], leg = [];
  defs.forEach((df, k) => {
    const rows = seriesQ(df.ind, df.geo, df.d, qs), col = PAL[k % PAL.length];
    const vals = rows.map(r => r == null ? null : R.v[r]);
    ser.push({ name: df.name, type: 'line', data: vals, symbolSize: 6, itemStyle: { color: col }, lineStyle: { color: col, width: 2 } });
    leg.push(df.name);
    if (rows.some(r => r != null && R.k[r] === 2 && R.lo[r] != null)) {
      ['lo', 'hi'].forEach(w => ser.push({ name: df.name + ' (' + (w === 'lo' ? 'мин' : 'макс') + ')', type: 'line', symbol: 'none',
        data: rows.map(r => r == null || R[w][r] == null ? null : R[w][r]), lineStyle: { color: col, type: 'dashed', width: 1, opacity: .6 },
        itemStyle: { color: col }, tooltip: { show: true } }));
    }
  });
  return { title: titleText ? { text: titleText, textStyle: { fontSize: 13 } } : undefined, tooltip: { trigger: 'axis' },
    legend: { data: leg, bottom: 0 }, grid: { left: 60, right: 20, top: titleText ? 56 : 30, bottom: 80 },
    xAxis: { type: 'category', data: qs.map(pLabel), axisLabel: { interval: 0, fontSize: 10, rotate: 30 } }, yAxis: { type: 'value', name: unit || '', scale: true }, series: ser };
}
function barOpt(names, vals, unit, horizontal, title) {
  const cat = { type: 'category', data: names, inverse: !!horizontal }, val = { type: 'value', name: unit || '' };
  return { title: title ? { text: title, textStyle: { fontSize: 13 } } : undefined, tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: horizontal ? 130 : 60, right: 40, top: title ? 56 : 30, bottom: horizontal ? 24 : 50, containLabel: false },
    xAxis: horizontal ? Object.assign({ axisLabel: { hideOverlap: true } }, val) : cat, yAxis: horizontal ? cat : val,
    series: [{ type: 'bar', data: vals, itemStyle: { color: '#2a6fb0' }, label: { show: true, position: horizontal ? 'right' : 'top', formatter: p => p.value == null ? '' : fmt(p.value) } }] };
}
// значения по разрезам: [{label, d, r}]
function dimRows(ind, code, key, P, filterFn) {
  const m = dimsOfIG.get(ind.idx + '|' + gIndex[geoFor(ind, code)]); const out = [];
  if (!m) return out;
  m.forEach((n, d) => {
    const ds = DD[d]; if (!ds) return;
    const o = dimsObj(ds); if (key && !(key in o)) return;
    if (filterFn && !filterFn(o)) return;
    const r = rowFor(ind, gIndex[geoFor(ind, code)], d, effP(ind, P));
    if (r != null && R.v[r] != null) out.push({ label: dimLabel(ds), d, r, o });
  });
  return out;
}

// ---------- таблицы Tabulator ----------
const tables = {};
function mkTable(id, el, opts) {
  const t = new Tabulator(el, Object.assign({ layout: 'fitColumns', height: 380, placeholder: 'нет данных', selectableRows: false }, opts));
  const w = { t, built: false, q: [] };
  t.on('tableBuilt', () => { w.built = true; w.q.forEach(f => f()); w.q = []; });
  tables[id] = w; return w;
}
function onBuilt(w, f) { if (w.built) f(); else w.q.push(f); }

// ---------- блоки интерфейса ----------
function fillHeader() {
  const sp = $('#sel-period'); sp.innerHTML = META.periods.map(p => '<option value="' + p + '">' + pLabel(p) + '</option>').join('');
  const sg = $('#sel-geo');
  sg.innerHTML = '<option value="RU">Россия</option><optgroup label="Субъекты">' +
    regions.map(r => '<option value="' + r.code + '">' + esc(r.name) + '</option>').join('') +
    '</optgroup><optgroup label="Города">' + cities.filter(c => !c.federal).map(c => '<option value="' + c.code + '">' + esc(c.name) + '</option>').join('') + '</optgroup>';
  $('#nav').innerHTML = SECTIONS.map(s => '<a href="#" data-sec="' + s[0] + '">' + s[1] + '</a>').join('');
  $('#nav').addEventListener('click', e => { const a = e.target.closest('a[data-sec]'); if (a) { e.preventDefault(); goSec(a.dataset.sec); } });
  const si = $('#sel-ind');
  si.innerHTML = mapIndsAll.map(i => '<option value="' + i.id + '">' + esc(i.name_ru) + ' (' + esc(i.unit) + ')</option>').join('');
  $('#banner-synth').hidden = !META.synthetic;
  $('#map-stub-note').hidden = !META.map_stub;
  $('#version').textContent = 'Атлас ' + META.atlas_version + ', данные на ' + META.data_as_of + ', сборка ' + META.git_commit + '. Актуальная версия — Releases репозитория.';
  $('#foot-version').textContent = $('#version').textContent;
  sp.addEventListener('change', () => setPeriod(sp.value));
  sg.addEventListener('change', () => setGeo(sg.value));
  si.addEventListener('change', () => { state.ind = si.value; state.indAuto = false; renderMapAndRegions(); writeHash(); });
  $('#sel-mode').addEventListener('change', e => { state.mode = e.target.value; renderMapAndRegions(); });
  $('#chk-cities').addEventListener('change', e => { state.cities = e.target.checked; renderMap(); });
}
function goSec(s) {
  state.sec = s; const el = document.getElementById(s);
  if (el) el.scrollIntoView({ block: 'start' });
  writeHash();
}
function renderHeader() {
  $('#sel-period').value = state.period; $('#sel-geo').value = state.geo;
  const si = $('#sel-ind');
  si.innerHTML = mapIndsAll.map(i => { const c = regCount(i, state.period);
    return '<option value="' + i.id + '">' + esc(i.name_ru) + ' (' + esc(i.unit) + ') — регионов: ' + c.n + '</option>'; }).join('');
  si.value = state.ind;
  const core = IND.filter(i => i.priority === 'core'); let n = 0;
  const g = 'RU';
  core.forEach(i => { const lv = i.geo_levels; const gg = lv.indexOf('country') >= 0 ? g : lv.indexOf('world') >= 0 ? 'WORLD' : null;
    if (gg ? hasAny(i, gg, state.period) : (geosOfI.get(i.idx) || new Set()).size > 0) n++; });
  $('#completeness').textContent = 'Полнота: ' + n + ' из ' + core.length + ' обязательных показателей имеют значение (' + pLabel(state.period) + ')';
  $('#completeness').title = 'Показатели с priority=core, у которых есть значение по РФ (или миру) за выбранный период. Нет значения — «нет данных», не ноль.';
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('on', a.dataset.sec === state.sec));
}

function kpiTile(ind) {
  const code = geoFor(ind, state.geo), d = defDims(ind), P = state.period;
  const eP = effP(ind, P);
  const dimsOnly = d == null && onlyInDims(ind);
  const html = cellFor(ind, code, d, P);
  const r = getRow(ind, code, d, P);
  const dl = d != null && DD[d] ? dimLabel(DD[d]) : '';
  const sub = [geoName(code), eP !== P ? 'за ' + eP + ' г.' : '', dl].filter(Boolean).join(' · ');
  return '<div class="kpi"><div class="nm" title="' + esc(ind.definition) + '">' + esc(ind.name_ru) + '</div><div class="val">' + html +
    '</div><div class="sub">' + esc(ind.unit) + '</div><div class="sub">' + esc(sub) + '</div><div class="sub">' +
    (dimsOnly ? onlyDimsHTML(ind) : r != null && R.v[r] != null ? yoyHTML(yoyPct(ind, code, d, P)) : '') + '</div></div>';
}
function renderKpi() { $('#kpi-body').innerHTML = IND.filter(i => i.kpi).map(kpiTile).join(''); }

// карта
let mapReady = false;
function ensureMap() {
  if (mapReady) return;
  const key = Object.keys(TOPO.objects)[0];
  const gj = topojson.feature(TOPO, TOPO.objects[key]);
  gj.features.forEach(f => { f.properties.name = f.properties.geo_code; });
  echarts.registerMap('RU', gj); mapReady = true;
}
function hatch() {
  const c = document.createElement('canvas'); c.width = c.height = 8; const x = c.getContext('2d');
  x.fillStyle = '#eeeeee'; x.fillRect(0, 0, 8, 8); x.strokeStyle = '#b5b5b5'; x.lineWidth = 1;
  x.beginPath(); x.moveTo(0, 8); x.lineTo(8, 0); x.stroke(); return { image: c, repeat: 'repeat' };
}
function mapValue(ind, code, P) {
  const r = getRow(ind, code, null, P); if (r == null || R.v[r] == null) return null;
  let v = R.v[r];
  if (state.mode === 'per1000') { const pop = (regByCode[code] || {}).pop; if (!pop) return null; v = v / pop * 1000; }
  else if (state.mode === 'yoy') { const p = yoyPct(ind, code, null, P); if (p == null) return null; v = p; }
  return { v, r };
}
function modeUnit(ind) { return state.mode === 'yoy' ? '% г/г' : state.mode === 'per1000' ? ind.unit + ' на 1 000 жителей' : ind.unit; }
function renderMap() {
  ensureMap();
  const ind = indById[state.ind], P = state.period;
  const data = [];
  regions.forEach(rg => { if (!rg.on_map) return; const mv = mapValue(ind, rg.code, P);
    if (mv) data.push({ name: rg.code, value: mv.v, r: mv.r, selected: rg.code === state.geo }); });
  const vals = data.map(x => x.value);
  let min = vals.length ? Math.min.apply(null, vals) : 0, max = vals.length ? Math.max.apply(null, vals) : 1;
  const diverge = state.mode === 'yoy';
  if (diverge) { const m = Math.max(Math.abs(min), Math.abs(max), 1e-9); min = -m; max = m; }
  if (min === max) { max = min + 1; }
  const nm = n => (regByCode[n] || cityByCode[n] || {}).name || n;
  const ser = [{ type: 'map', geoIndex: 0, name: ind.name_ru, data: data, selectedMode: 'single' }];
  if (state.cities) {
    ser.push({ type: 'scatter', coordinateSystem: 'geo', symbolSize: 7, itemStyle: { color: '#c62828', opacity: .8 },
      data: cities.filter(c => c.lat != null && c.lon != null).map(c => {
        const gv = getRow(ind, c.code, null, P); const rr = gv != null && R.v[gv] != null ? gv : null;
        return { name: c.code, value: [c.lon, c.lat, rr == null ? null : R.v[rr]] }; }) });
  }
  const opt = {
    tooltip: { trigger: 'item', formatter: p => {
      if (p.seriesType === 'scatter') return esc(nm(p.name)) + '<br>' + (p.value[2] == null ? 'нет данных' : fmt(p.value[2]) + ' ' + esc(ind.unit));
      const rg = regByCode[p.name]; if (!rg) return esc(p.name);
      if (p.value == null || isNaN(p.value)) return esc(rg.name) + '<br>нет данных';
      const d = data.find(x => x.name === p.name); const r = d && d.r; const k = r == null ? null : R.k[r];
      return esc(rg.name) + '<br>' + fmt(p.value) + ' ' + esc(modeUnit(ind)) + (k == null ? '' : '<br>' + KIND_FULL[k]) +
        (k === 2 && R.lo[r] != null ? ' (' + fmt(R.lo[r]) + '–' + fmt(R.hi[r]) + ')' : '') +
        (r != null && isPost(ind, r, effP(ind, P)) ? '<br>' + esc(postNote(r)) : ''); } },
    visualMap: { type: 'continuous', min: min, max: max, seriesIndex: 0, calculable: true, orient: 'horizontal', left: 'center', bottom: 6, itemWidth: 14, itemHeight: 220,
      text: [fmt(max, 1), fmt(min, 1)], inRange: { color: diverge ? ['#b3261e', '#f5f5f0', '#2e7d32'] : ['#e8f1fa', '#2a6fb0', '#0b2f55'] }, outOfRange: { color: ['#eee'] } },
    geo: { map: 'RU', roam: false, aspectScale: META.map_stub ? 0.9 : 0.75, itemStyle: { areaColor: hatch(), borderColor: '#777', borderWidth: .5 },
      emphasis: { itemStyle: { areaColor: '#ffe082' }, label: { show: false } }, select: { itemStyle: { borderColor: '#000', borderWidth: 2 }, label: { show: false } },
      label: META.map_stub ? { show: true, fontSize: 9, color: '#222', formatter: p => p.name.replace('RU-', '') } : { show: false },
      left: 0, right: 0, top: 0, bottom: 56 },
    series: ser };
  const c = chart('map-chart', opt);
  if (c && !c.__bound) {
    c.__bound = true;
    c.on('click', p => { if (p.seriesType === 'scatter') setGeo(p.name); else if (p.name && regByCode[p.name]) setGeo(p.name); });
  }
  const npost = data.filter(x => x.r != null && isPost(ind, x.r, effP(ind, P))).length;
  const mp = $('#map-info'); mp.innerHTML = esc(ind.name_ru + ', ' + pLabel(effP(ind, P)) + ', ' + modeUnit(ind) + '. Регионов с данными: ' + data.length + ' из ' +
    regions.filter(r => r.on_map).length + '. ' + (state.mode === 'per1000' && !ind.additive ? 'Для неаддитивного показателя пересчёт на жителей условен. ' : '')) +
    (npost ? ' Значения на дату среза, после конца периода: ' + npost + ' (подробности — во всплывающей подсказке).' : '') +
    (onlyInDims(ind) ? ' ' + onlyDimsHTML(ind) + '.' : '');
  const miss = regions.filter(r => !r.on_map).map(r => r.name);
  $('#map-missing').textContent = miss.length ? 'Нет на карте (нет открытых границ), данные — в таблицах: ' + miss.join(', ') + '.' : 'Нет на карте (нет открытых границ): все субъекты с границами.';
}

// регионы
function regionRows() {
  const ind = indById[state.ind], P = state.period; const rows = [];
  regions.forEach(rg => {
    const r = getRow(ind, rg.code, null, P), p = yoyPct(ind, rg.code, null, P);
    const v = r != null && R.v[r] != null ? R.v[r] : null;
    rows.push({ code: rg.code, name: rg.name, fd: (fdByCode[rg.fd] || {}).name || rg.fd, pop: rg.pop, val: v, vh: cellFor(ind, rg.code, null, P),
      per1000: v != null && rg.pop ? v / rg.pop * 1000 : null, yoy: p, on_map: rg.on_map });
  });
  return rows;
}
function renderRegions() {
  const ind = indById[state.ind], rows = regionRows();
  $('#regions-title').innerHTML = esc(ind.name_ru + ', ' + pLabel(effP(ind, state.period)) + ', ' + ind.unit) + (onlyInDims(ind) ? '. ' + onlyDimsHTML(ind) + '.' : '');
  const top = rows.filter(r => r.val != null).sort((a, b) => b.val - a.val).slice(0, 15);
  chart('regions-chart', barOpt(top.map(r => r.name), top.map(r => r.val), ind.unit, true, 'Рейтинг: первые 15 субъектов'));
  const w = tables.regions;
  const apply = () => { w.t.replaceData(rows).then(() => { highlightRegion(); }); };
  onBuilt(w, apply);
}
function highlightRegion() {
  const w = tables.regions; if (!w || !w.built) return;
  w.t.getRows().forEach(r => { const el = r.getElement(); if (el) el.classList.toggle('sel', r.getData().code === state.geo); });
}
function initRegionsTable() {
  $('#regions-body').innerHTML = '<p id="regions-title" class="muted"></p><div class="controls"><input type="text" id="reg-filter" placeholder="Поиск по названию">' +
    '<span class="muted">Клик по строке выбирает регион и фильтрует таблицу городов.</span></div><div class="grid-reg"><div id="regions-table"></div><div id="regions-chart" class="chart" style="height:420px"></div></div>';
  const numCol = (title, field, dec) => ({ title, field, hozAlign: 'right', sorter: 'number', sorterParams: { alignEmptyValues: 'bottom' },
    formatter: c => { const v = c.getValue(); return v == null ? '<span class="nd">нет данных</span>' : fmt(v, dec); } });
  const w = mkTable('regions', '#regions-table', { height: 420, index: 'code', data: [], columns: [
    { title: 'Субъект', field: 'name', minWidth: 160, formatter: c => { const d = c.getData(); return esc(d.name) + (d.on_map ? '' : ' <span class="muted">(нет на карте)</span>'); } },
    { title: 'ФО', field: 'fd', width: 120 },
    Object.assign(numCol('Население', 'pop', 0), { width: 95 }),
    { title: 'Значение', field: 'val', hozAlign: 'right', sorter: 'number', sorterParams: { alignEmptyValues: 'bottom' }, formatter: c => c.getData().vh, width: 235 },
    Object.assign(numCol('на 1 000', 'per1000', 2), { width: 100 }),
    Object.assign(numCol('г/г, %', 'yoy', 1), { width: 90 })] });
  w.t.on('rowClick', (e, row) => setGeo(row.getData().code));
  $('#reg-filter').addEventListener('input', e => { const v = e.target.value.toLowerCase();
    onBuilt(w, () => w.t.setFilter(row => row.name.toLowerCase().indexOf(v) >= 0)); });
}

// города
const CITY_GROUPS = [['', 'все группы'], ['1000+', '1 млн и более'], ['500-999', '500–999 тыс.'], ['400-499', '400–499 тыс.'], ['300-399', '300–400 тыс. (подгруппа)']];
const cityInds = IND.filter(i => i.geo_levels.indexOf('city') >= 0 && !(i.dims || []).length);
let cityInd = null, cityGroup = '';
function cityRows() {
  const ind = indById[cityInd], P = state.period;
  return cities.map(c => {
    const code = c.federal ? c.region : c.code;
    const r = getRow(ind, code, null, P), v = r != null && R.v[r] != null ? R.v[r] : null;
    return { code: c.code, name: c.name, region: (regByCode[c.region] || {}).name || c.region, regionCode: c.region, pop: c.pop, group: c.group,
      val: v, vh: cellFor(ind, code, null, P) + (c.federal ? ' <span class="muted">(данные субъекта)</span>' : '') };
  });
}
function applyCityFilter() {
  const w = tables.cities; if (!w) return;
  onBuilt(w, () => {
    const f = [];
    if (cityGroup) f.push(r => r.group === cityGroup);
    if (regByCode[state.geo]) f.push(r => r.regionCode === state.geo);
    else if (cityByCode[state.geo]) f.push(r => r.code === state.geo);
    w.t.setFilter(row => f.every(fn => fn(row)));
    const g = state.geo, regName = regByCode[g] ? regByCode[g].name : cityByCode[g] ? cityByCode[g].name : '';
    $('#cities-filter-note').innerHTML = regName ? 'Фильтр: <b>' + esc(regName) + '</b> <a href="#" id="cities-reset">показать всю Россию</a>' : 'Фильтр по территории не задан (показана вся Россия).';
    const rs = $('#cities-reset'); if (rs) rs.addEventListener('click', e => { e.preventDefault(); setGeo('RU'); });
    $('#cities-count').textContent = 'Строк: ' + w.t.getDataCount('active');
  });
}
function initCities() {
  cityInd = (cityInds.find(i => i.priority === 'core' && geosOfI.has(i.idx) && Array.from(geosOfI.get(i.idx)).some(g => levelOf(DG[g]) === 'city')) || cityInds[0] || IND[0]).id;
  $('#cities-body').innerHTML = '<div class="controls"><label>Показатель <select id="city-ind">' + cityInds.map(i => '<option value="' + i.id + '">' + esc(i.name_ru) + ' (' + esc(i.unit) + ')</option>').join('') +
    '</select></label><label>Группа <select id="city-group">' + CITY_GROUPS.map(g => '<option value="' + g[0] + '">' + g[1] + '</option>').join('') +
    '</select></label><span id="cities-filter-note" class="muted"></span><span id="cities-count" class="muted"></span></div><div id="cities-table"></div>';
  $('#city-ind').value = cityInd;
  $('#city-ind').addEventListener('change', e => { cityInd = e.target.value; renderCities(); });
  $('#city-group').addEventListener('change', e => { cityGroup = e.target.value; applyCityFilter(); });
  const w = mkTable('cities', '#cities-table', { height: 380, index: 'code', data: [], columns: [
    { title: 'Город', field: 'name', minWidth: 140 }, { title: 'Субъект', field: 'region', minWidth: 160 },
    { title: 'Население', field: 'pop', hozAlign: 'right', sorter: 'number', width: 100, formatter: c => fmt(c.getValue(), 0) },
    { title: 'Группа, тыс.', field: 'group', width: 100 },
    { title: 'Значение', field: 'val', hozAlign: 'right', sorter: 'number', sorterParams: { alignEmptyValues: 'bottom' }, formatter: c => c.getData().vh, width: 230 }] });
  w.t.on('rowClick', (e, row) => { const d = row.getData(); const c = cityByCode[d.code]; if (c && !c.federal) setGeo(d.code); else setGeo(d.regionCode); });
}
function renderCities() {
  const w = tables.cities; onBuilt(w, () => { w.t.replaceData(cityRows()).then(applyCityFilter); });
}

// универсальная таблица показателей раздела
function indTable(sec, filterFn, geoCode) {
  const P = state.period; let html = '<table class="t"><thead><tr><th>Показатель</th><th class="num">Значение</th><th>Единица</th><th>Изменение</th></tr></thead><tbody>';
  IND.filter(i => i.section === sec && (!filterFn || filterFn(i))).forEach(ind => {
    const code = geoFor(ind, geoCode || state.geo);
    const m = dimsOfIG.get(ind.idx + '|' + gIndex[code]);
    const terr = code !== state.geo ? ' <span class="muted">(' + esc(geoName(code)) + ')</span>' : '';
    const tag = ind.priority === 'core' ? '' : ' <span class="muted">доп.</span>';
    if (!m || !m.size) {
      html += '<tr><td title="' + esc(ind.definition) + '">' + esc(ind.name_ru) + tag + terr + '</td><td class="num"><span class="nd">нет данных</span></td><td>' + esc(ind.unit) + '</td><td></td></tr>';
      return;
    }
    const ds = Array.from(m.keys()).sort((a, b) => DD[a] < DD[b] ? -1 : 1);
    if (ds.length > 1 && ds.every(d => { const r = getRow(ind, code, d, P); return r == null || R.v[r] == null; })) {
      let lk = null; ds.forEach(d => { const r = lastKnown(ind, gIndex[code], d, effP(ind, P)); if (r != null && (lk == null || PEND[R.p[r]] > PEND[R.p[lk]])) lk = r; });
      html += '<tr><td title="' + esc(ind.definition) + '">' + esc(ind.name_ru) + tag + terr + '<div class="muted">разрезов: ' + ds.length + ', во всех нет данных за период</div></td><td class="num"><span class="nd">нет данных</span>' +
        (lk != null && ind.period_type === 'point' ? ' <span class="last">последнее известное: ' + esc(fmtDate(DP[R.p[lk]])) + '</span>' : '') + '</td><td>' + esc(ind.unit) + '</td><td></td></tr>';
      return;
    }
    const shown = ds.slice(0, 12);
    shown.forEach((d, k) => {
      const r = getRow(ind, code, d, P);
      const nm = k === 0 ? esc(ind.name_ru) + tag + terr : '';
      const lbl = DD[d] ? '<div class="muted">' + esc(dimLabel(DD[d])) + '</div>' : '';
      html += '<tr><td title="' + esc(ind.definition) + '">' + nm + lbl + '</td><td class="num">' + cellFor(ind, code, d, P) + '</td><td>' + esc(ind.unit) + '</td><td>' +
        (r != null && R.v[r] != null ? yoyHTML(yoyPct(ind, code, d, P)) : '') + '</td></tr>';
    });
    if (ds.length > shown.length) html += '<tr><td class="muted" colspan="4">… ещё разрезов: ' + (ds.length - shown.length) + '</td></tr>';
  });
  return html + '</tbody></table>';
}
function chartBox(id, h) { return '<div class="card"><div id="' + id + '" class="chart" style="height:' + (h || 300) + 'px"></div></div>'; }
function noteHTML(s) { return '<p class="muted">' + s + '</p>'; }

function lineDefs(ids, code, nameFn) {
  const out = [];
  ids.forEach(id => { const ind = indById[id]; if (!ind) return; const g = geoFor(ind, code); out.push({ name: nameFn ? nameFn(ind) : ind.name_ru, ind, geo: g, d: defDims(ind) }); });
  return out;
}
function renderMarket() {
  const qs = periodsQ(), c = state.geo;
  chart('mkt-turn', lineOpt(lineDefs(['mkt.turnover'], c), qs, 'млрд руб.', 'Объём рынка (собственная оценка), ' + geoName(geoFor(indById['mkt.turnover'] || IND[0], c))));
  // сравнение кварталов 2026 с теми же кварталами 2025 (У3)
  const ind = indById['mkt.trips'], g = geoFor(ind, c);
  const row = y => [1, 2, 3, 4].map(q => { const r = getRow(ind, g, null, y + 'Q' + q, true); return r != null && R.v[r] != null ? R.v[r] : null; });
  const ys = Array.from(new Set(META.periods.filter(p => /Q/.test(p)).map(p => p.slice(0, 4))));
  chart('mkt-yoy', { title: { text: 'Поездки по кварталам: год к году (' + geoName(g) + ')', textStyle: { fontSize: 13 } }, tooltip: { trigger: 'axis' }, legend: { bottom: 0 },
    grid: { left: 60, right: 20, top: 56, bottom: 50 }, xAxis: { type: 'category', data: ['I кв.', 'II кв.', 'III кв.', 'IV кв.'] }, yAxis: { type: 'value', name: 'млн поездок' },
    series: ys.filter(y => row(y).some(v => v != null)).map((y, k) => ({ name: y, type: 'bar', data: row(y), itemStyle: { color: PAL[k] } })) });
}
function initMarket() {
  $('#market-body').innerHTML = '<div class="grid2">' + chartBox('mkt-turn') + chartBox('mkt-yoy') + '</div><div id="market-table"></div>';
}
function initSimple(id, boxes) { $('#' + id + '-body').innerHTML = (boxes ? '<div class="grid2">' + boxes.map(b => chartBox(b)).join('') + '</div>' : '') + '<div id="' + id + '-table"></div>'; }

function renderAggregators() {
  const P = state.period, aggs = D.reference.aggregators.filter(a => { const ind = indById['prt.aggregator_presence']; return ind && Array.from(dimsOfIG.entries()).some(([k, m]) => k.split('|')[0] == ind.idx && m.has(dIndex['aggregator=' + a.id])); });
  const ind = indById['prt.aggregator_presence'];
  let cs = cities.filter(c => !c.federal);
  if (regByCode[state.geo]) cs = cs.filter(c => c.region === state.geo); else if (cityByCode[state.geo]) cs = cs.filter(c => c.code === state.geo);
  let h = '<h3>Присутствие агрегаторов по городам (' + pLabel(effP(ind || {}, P)) + ')</h3>';
  const anyPres = ind && cs.some(c => aggs.some(a => { const r = getRow(ind, c.code, dIndex['aggregator=' + a.id], P); return r != null && R.v[r] != null; }));
  if (!ind || !aggs.length || !anyPres) h += '<p class="nd">нет данных за выбранный период</p>';
  else {
    h += '<div style="max-height:380px;overflow:auto"><table class="t matrix"><thead><tr><th>Город</th>' + aggs.map(a => '<th class="c">' + esc(a.name) + '</th>').join('') + '</tr></thead><tbody>';
    cs.forEach(c => { h += '<tr><td>' + esc(c.name) + '</td>' + aggs.map(a => {
      const r = getRow(ind, c.code, dIndex['aggregator=' + a.id], P);
      if (r == null || R.v[r] == null) return '<td class="c n" title="нет данных">нет данных</td>';
      const po = isPost(ind, r, effP(ind, P));
      return '<td class="c ' + (R.v[r] ? 'y' : 'n') + '"><span class="v" data-r="' + r + '">' + (R.v[r] ? '✓' : '—') + '</span>' + (po ? '<sup class="postmark" title="' + esc(postNote(r)) + '">*</sup>' : '') + '</td>'; }).join('') + '</tr>'; });
    h += '</tbody></table></div>' + (cs.some(c => aggs.some(a => { const r = getRow(ind, c.code, dIndex['aggregator=' + a.id], P); return r != null && isPost(ind, r, effP(ind, P)); })) ? '<p class="muted">* значение на дату среза выпуска, после конца периода (подробности — во всплывающей подсказке)</p>' : '') + (cs.length ? '' : '<p class="nd">В выбранной территории нет городов 300k+.</p>');
  }
  const com = indById['prt.aggregator_commission'];
  let t = '';
  if (com) {
    const rows = dimRows(com, state.geo, 'aggregator', P, o => !o.stat || o.stat === 'avg');
    t += '<h3>Комиссии агрегаторов (' + esc(geoName(geoFor(com, state.geo))) + ')</h3><table class="t"><thead><tr><th>Агрегатор</th><th class="num">Комиссия, %</th></tr></thead><tbody>' +
      (rows.length ? rows.map(x => '<tr><td>' + esc(x.label) + '</td><td class="num">' + numHTML(x.r, { P: effP(com, P) }) + '</td></tr>').join('') : '<tr><td colspan="2" class="nd">нет данных</td></tr>') + '</tbody></table>';
  }
  $('#aggregators-table').innerHTML = h + t + '<h3>Остальные показатели раздела</h3>' + indTable('aggregators', i => ['prt.aggregator_presence', 'prt.aggregator_commission'].indexOf(i.id) < 0);
  const sh = indById['prt.aggregator_share'];
  const rows = sh ? dimRows(sh, state.geo, 'aggregator', P) : [];
  const merged = {}; rows.forEach(x => { const a = x.o.aggregator; if (!(a in merged) || R.v[x.r] > merged[a].v) merged[a] = { v: R.v[x.r], label: aggName[a] || a }; });
  const arr = Object.values(merged).sort((a, b) => b.v - a.v);
  chart('agg-share', barOpt(arr.map(x => x.label), arr.map(x => x.v), '%', true, 'Доли агрегаторов (оценка), ' + geoName(geoFor(sh || IND[0], state.geo))));
}
function dimBars(chartId, indId, key, title, horizontal, P, labelFn, topN) {
  const ind = indById[indId]; if (!ind) return;
  const rows = dimRows(ind, state.geo, key, P);
  const agg = {}; rows.forEach(x => { const lb = labelFn ? labelFn(x.o[key]) : x.o[key]; if (!(lb in agg) || R.v[x.r] > agg[lb]) agg[lb] = R.v[x.r]; });
  let arr = Object.entries(agg).sort((a, b) => b[1] - a[1]); if (topN) arr = arr.slice(0, topN);
  chart(chartId, barOpt(arr.map(a => a[0]), arr.map(a => a[1]), ind.unit, horizontal, title + ', ' + geoName(geoFor(ind, state.geo))));
}
function renderFleet() {
  const P = state.period, c = state.geo;
  const ids = ['flt.vehicle_records', 'flt.permits_active', 'flt.vehicles_permitted', 'flt.vehicles_on_line'];
  const names = ['Записи в реестре', 'Действующие разрешения', 'Автомобили с разрешением', 'На линии'];
  const vals = ids.map(id => { const ind = indById[id]; const r = ind ? getRow(ind, geoFor(ind, c), null, P) : null; return r != null ? R.v[r] : null; });
  chart('flt-funnel', barOpt(names, vals, 'шт.', true, 'Воронка парка: ' + geoName(c) + ' (' + pLabel(P) + '); пропуск — «нет данных»'));
  dimBars('flt-make', 'flt.vehicles_by_make', 'make', 'Парк по маркам', true, P, v => makeName[v] || v, 10);
  dimBars('flt-age', 'flt.age_share', 'age_band', 'Возраст парка, доля', false, P, v => v + ' лет');
  dimBars('flt-pt', 'flt.vehicles_by_powertrain', 'powertrain', 'Парк по типу привода', false, P, v => DIM_RU[v] || v);
  $('#fleet-table').innerHTML = indTable('fleet');
}
function renderRenewal() {
  const qs = periodsQ(), c = state.geo;
  chart('ren-line', lineOpt(lineDefs(['ren.permits_issued', 'ren.permits_cancelled', 'ren.retirement'], c), qs, 'шт.', 'Разрешения и выбытие, ' + geoName(c)));
  chart('ren-new', lineOpt(lineDefs(['ren.first_permit_new_vehicles', 'ren.leasing_taxi_vehicles'], c), qs, 'авто', 'Новые автомобили и лизинг, ' + geoName(c)));
  $('#renewal-table').innerHTML = indTable('renewal');
}
let tcoModel = null;
function renderEconomics() {
  const ind = indById['eco.tco_per_km'], P = state.period;
  let h = '<h3>Стоимость владения (TCO): две позиции рядом, руб./км</h3>';
  const rows = {};
  if (ind) {
    const m = dimsOfIG.get(ind.idx + '|' + gIndex['RU']);
    if (m) m.forEach((n, d) => { const o = dimsObj(DD[d]); const r = rowFor(ind, gIndex['RU'], d, effP(ind, P)); if (!o.model) return;
      (rows[o.model] = rows[o.model] || {})[o.position || '—'] = r; });
  }
  const models = Object.keys(rows);
  if (!models.length) h += '<p class="nd">нет данных</p>';
  else {
    h += '<table class="t"><thead><tr><th>Модель</th><th class="num">Таксопарк в лизинге</th><th class="num">Самозанятый на своей машине</th></tr></thead><tbody>' +
      models.map(mo => '<tr><td>' + esc(dimLabel('model=' + mo)) + '</td><td class="num">' + numHTML(rows[mo].fleet_leasing, { P: effP(ind, P) }) + '</td><td class="num">' + numHTML(rows[mo].selfemployed, { P: effP(ind, P) }) + '</td></tr>').join('') + '</tbody></table>';
  }
  h += '<div class="controls" style="margin-top:10px"><label>Структура затрат, модель <select id="tco-model">' + models.map(mo => '<option value="' + esc(mo) + '"' + (mo === tcoModel ? ' selected' : '') + '>' + esc(dimLabel('model=' + mo)) + '</option>').join('') + '</select></label></div>' + chartBox('eco-items', 340);
  h += '<h3>Остальные показатели</h3>' + indTable('economics', i => ['eco.tco_per_km', 'eco.tco_by_item'].indexOf(i.id) < 0);
  $('#economics-body').innerHTML = h;
  if (!tcoModel || models.indexOf(tcoModel) < 0) tcoModel = models[0] || null;
  const sel = $('#tco-model'); if (sel) { sel.value = tcoModel || ''; sel.addEventListener('change', e => { tcoModel = e.target.value; drawTcoItems(); }); }
  drawTcoItems();
}
function drawTcoItems() {
  const ind = indById['eco.tco_by_item']; if (!ind || !tcoModel) return;
  const P = state.period, g = gIndex['RU'], items = {}, pos = ['fleet_leasing', 'selfemployed'];
  const m = dimsOfIG.get(ind.idx + '|' + g); if (!m) return;
  m.forEach((n, d) => { const o = dimsObj(DD[d]); if (o.model !== tcoModel || !o.cost_item) return;
    const r = rowFor(ind, g, d, effP(ind, P)); if (r == null || R.v[r] == null) return;
    (items[o.cost_item] = items[o.cost_item] || {})[o.position] = R.v[r]; });
  const keys = Object.keys(items);
  chart('eco-items', { title: { text: 'Структура затрат, руб./км', textStyle: { fontSize: 13 } }, tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } }, legend: { bottom: 0 },
    grid: { left: 150, right: 20, top: 56, bottom: 50 }, xAxis: { type: 'value' }, yAxis: { type: 'category', data: pos.map(p => DIM_RU[p]) },
    series: keys.map((k, i) => ({ name: DIM_RU[k] || k, type: 'bar', stack: 'tco', data: pos.map(p => items[k][p] == null ? null : items[k][p]), itemStyle: { color: PAL[i % PAL.length] } })) });
}
function renderElectrification() {
  chart('ele-line', lineOpt(lineDefs(['ele.ev_share'], state.geo), periodsQ(), '%', 'Доля электромобилей в парке, ' + geoName(state.geo)));
  chart('ele-ch', lineOpt(lineDefs(['ele.charging_points'], state.geo), periodsQ(), 'станций', 'Зарядные станции, ' + geoName(state.geo)));
  $('#electrification-table').innerHTML = indTable('electrification');
}

// регулирование
let regTopic = '', regAll = false;
function renderRegulation() {
  const topics = Array.from(new Set(D.regulations.map(n => n.topic))).sort();
  const g = state.geo, scope = new Set(['RU']); if (regByCode[g]) scope.add(g); if (cityByCode[g]) { scope.add(g); scope.add(cityByCode[g].region); }
  let list = D.regulations.filter(n => (regAll || scope.has(n.geo_code)) && (!regTopic || n.topic === regTopic));
  list = list.slice().sort((a, b) => (b.effective_from || '').localeCompare(a.effective_from || ''));
  let h = '<div class="controls"><label>Тема <select id="reg-topic"><option value="">все</option>' + topics.map(t => '<option' + (t === regTopic ? ' selected' : '') + '>' + esc(t) + '</option>').join('') + '</select></label>' +
    '<label><input type="checkbox" id="reg-all"' + (regAll ? ' checked' : '') + '> все территории</label><span class="muted">Территория: ' + esc(geoName(g)) + '; норм: ' + list.length + '</span></div>';
  h += list.length ? list.map(n => '<div class="norm"><b>' + esc(n.title) + '</b> <span class="st">' + esc(n.doc_type) + (n.doc_number ? ' ' + esc(n.doc_number) : '') + ' · ' + esc(geoName(n.geo_code)) + ' · ' + esc(n.status) +
    (n.effective_from ? ' · с ' + esc(n.effective_from) : '') + (n.effective_to ? ' по ' + esc(n.effective_to) : '') + ' · тема: ' + esc(n.topic) + '</span><div>' + esc(n.summary) + '</div><div class="st">источник: <a href="#" class="srclink" data-src="' + esc(n.source_id) + '">' + esc(n.source_id) + '</a></div></div>').join('') : '<p class="nd">нет данных</p>';
  h += '<h3>Показатели регулирования</h3>' + indTable('regulation');
  $('#regulation-body').innerHTML = h;
  $('#reg-topic').addEventListener('change', e => { regTopic = e.target.value; renderRegulation(); });
  $('#reg-all').addEventListener('change', e => { regAll = e.target.checked; renderRegulation(); });
}
document.addEventListener('click', e => { const a = e.target.closest && e.target.closest('a.seclink'); if (a) { e.preventDefault(); goSec(a.dataset.sec); } });
document.addEventListener('click', e => { const a = e.target.closest && e.target.closest('a.srclink'); if (a) { e.preventDefault(); gotoSource(a.dataset.src); } });

// прогноз
let fctInd = null;
function renderForecast() {
  const inds = IND.filter(i => i.block === 'fct');
  if (!fctInd || !indById[fctInd]) fctInd = (inds.find(i => i.priority === 'core') || inds[0] || {}).id;
  const ind = indById[fctInd];
  let h = '<div class="controls"><label>Показатель <select id="fct-ind">' + inds.map(i => '<option value="' + i.id + '"' + (i.id === fctInd ? ' selected' : '') + '>' + esc(i.name_ru) + ' (' + esc(i.unit) + ')</option>').join('') + '</select></label>' +
    '<span class="muted">Три сценария до 2030 года; допущения — в разделе «Методология».</span></div>' + chartBox('fct-chart', 340) + '<div id="fct-table"></div>';
  $('#forecast-body').innerHTML = h;
  $('#fct-ind').addEventListener('change', e => { fctInd = e.target.value; renderForecast(); });
  if (!ind) { $('#fct-table').innerHTML = '<p class="nd">нет данных</p>'; return; }
  const code = geoFor(ind, state.geo), g = gIndex[code];
  const m = dimsOfIG.get(ind.idx + '|' + g), byScen = {};
  const years = new Set();
  if (m) m.forEach((n, d) => { const o = dimsObj(DD[d]); if (!o.scenario) return;
    if (Object.keys(o).length > 1) { return; }   // только итог по сценарию, без дополнительных разрезов
    const a = series.get(ind.idx + '|' + g + '|' + d) || []; byScen[o.scenario] = a; a.forEach(r => years.add(DP[R.p[r]])); });
  const ys = Array.from(years).sort(), order = ['pess', 'base', 'opt'];
  if (!ys.length) { $('#fct-table').innerHTML = '<p class="nd">нет данных (' + esc(geoName(code)) + ')</p>'; chart('fct-chart', { title: { text: 'нет данных' } }); return; }
  const ser = order.filter(s => byScen[s]).map((s, k) => ({ name: DIM_RU[s], type: 'line', symbolSize: 6, itemStyle: { color: ['#c62828', '#2a6fb0', '#2e7d32'][k] }, lineStyle: { color: ['#c62828', '#2a6fb0', '#2e7d32'][k] },
    data: ys.map(y => { const r = (byScen[s] || []).find(x => DP[R.p[x]] === y); return r != null && R.v[r] != null ? R.v[r] : null; }) }));
  chart('fct-chart', { title: { text: ind.name_ru + ', ' + geoName(code), textStyle: { fontSize: 13 } }, tooltip: { trigger: 'axis' }, legend: { bottom: 0 }, grid: { left: 60, right: 20, top: 56, bottom: 50 },
    xAxis: { type: 'category', data: ys }, yAxis: { type: 'value', name: ind.unit, scale: true }, series: ser });
  $('#fct-table').innerHTML = '<table class="t"><thead><tr><th>Год</th>' + order.map(s => '<th class="num">' + DIM_RU[s] + '</th>').join('') + '</tr></thead><tbody>' +
    ys.map(y => '<tr><td>' + y + '</td>' + order.map(s => { const r = (byScen[s] || []).find(x => DP[R.p[x]] === y); return '<td class="num">' + numHTML(r == null ? null : r) + '</td>'; }).join('') + '</tr>').join('') + '</tbody></table>';
}

// статические разделы
function renderStatic() {
  $('#methodology-body').innerHTML = D.methodology.length ? D.methodology.map(m => '<details class="meth" id="meth-' + esc(m.id) + '"><summary>' + esc(m.title) + ' <span class="muted">(' + esc(m.id) + ')</span></summary>' + m.html + '</details>').join('') : '<p class="nd">нет данных: методики появятся в methodology/*.md</p>';
  const libs = D.libs.map(l => '<li>' + esc(l.name) + ' ' + esc(l.version) + ' — ' + esc(l.license) + ' (<a href="' + esc(l.source_url) + '" rel="noopener">' + esc(l.source_url) + '</a>)</li>').join('');
  $('#sources-body').innerHTML = '<table class="t"><thead><tr><th>Код</th><th>Организация</th><th>Документ</th><th>Опубл.</th><th>Проверено</th><th>Тип</th><th>Доступ</th></tr></thead><tbody>' +
    D.sources.map(s => '<tr id="src-' + esc(s.id) + '"><td>' + esc(s.id) + '</td><td>' + esc(s.org) + '</td><td><a href="' + esc(s.url) + '" rel="noopener">' + esc(s.title || s.url) + '</a></td><td>' + esc(s.published) + '</td><td>' + esc(s.checked) + '</td><td>' + esc(s.primary) + '</td><td>' + esc(s.access) + '</td></tr>').join('') + '</tbody></table>' +
    '<h3>Библиотеки и лицензии</h3><ul>' + libs + '</ul><p class="muted">Границы субъектов: © участники OpenStreetMap, ODbL 1.0.</p>' +
    (META.unknown_sources && META.unknown_sources.length ? '<p class="muted">Источники, на которые есть ссылки в данных, но нет в реестре: ' + esc(META.unknown_sources.join(', ')) + '</p>' : '');
  $('#errata-body').innerHTML = D.errata.length ? '<table class="t"><thead><tr><th>Дата</th><th>Файл / показатель</th><th>Было</th><th>Стало</th><th>Причина</th></tr></thead><tbody>' + D.errata.map(e => '<tr><td>' + esc(e.date) + '</td><td>' + esc(e.file) + '</td><td>' + esc(e.was) + '</td><td>' + esc(e.now) + '</td><td>' + esc(e.reason) + '</td></tr>').join('') + '</tbody></table>' : '<p class="nd">нет данных</p>';
}

// ---------- управление ----------
function renderMapAndRegions() { renderHeader(); renderMap(); renderRegions(); renderCities(); }
function renderAll() {
  const t0 = performance.now();
  renderHeader(); renderKpi(); renderMap(); renderRegions(); renderCities();
  $('#market-table').innerHTML = indTable('market');
  renderMarket(); renderAggregators(); renderFleet(); renderRenewal(); renderEconomics(); renderElectrification(); renderRegulation(); renderForecast();
  highlightRegion();
  api.lastRenderMs = performance.now() - t0;
}
function setPeriod(p) { state.period = p; if (state.indAuto) state.ind = pickDefaultInd(); writeHash(); renderAll(); }
function setGeo(g) {
  state.geo = g; writeHash();
  const t0 = performance.now();
  renderHeader(); renderKpi(); renderMap(); applyCityFilter(); highlightRegion();
  $('#market-table').innerHTML = indTable('market'); renderMarket(); renderAggregators(); renderFleet(); renderRenewal(); renderElectrification(); renderRegulation(); renderForecast();
  api.lastRenderMs = performance.now() - t0;
}
const api = { state, charts, tables, setGeo, setPeriod, lastRenderMs: 0, indById, cities, regions };
window.__atlas = api;

fillHeader();
initMarket(); initRegionsTable(); initCities();
initSimple('aggregators', ['agg-share']);
initSimple('fleet', ['flt-funnel', 'flt-make', 'flt-age', 'flt-pt']);
initSimple('renewal', ['ren-line', 'ren-new']);
initSimple('electrification', ['ele-line', 'ele-ch']);
renderStatic();
readHash();
renderAll();
if (state.sec) goSec(state.sec);
window.addEventListener('hashchange', () => { readHash(); renderAll(); if (state.sec) { const el = document.getElementById(state.sec); if (el) el.scrollIntoView(); } });
window.addEventListener('resize', () => Object.keys(charts).forEach(k => charts[k].resize()));
})();
