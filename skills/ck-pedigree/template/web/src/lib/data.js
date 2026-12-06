// Data exported from the research repo by tools/export_web.py (re-run `npm run data` after changes).
import site from '../data/site.json';

export const { people, families, lines, stats, issues, hypotheses, docs, config } = site;
/** Počet rodů slovem pro nadpisy („Osm rodů“). */
export const linesTitle = (n) => (['Žiadny rod', 'Jeden rod', 'Dva rody', 'Tri rody', 'Štyri rody', 'Päť rodov', 'Šesť rodov', 'Sedem rodov', 'Osem rodov'][n] ?? `${n} rodov`);
export const root = people[site.root];
export const records = Object.fromEntries(site.records.map((r) => [r.key, r]));
export const recordList = site.records;
export const byK = Object.fromEntries([
  ...Object.values(people).map((p) => [p.k, p]),
  ...Object.entries(site.aliases ?? {}).map(([k, slug]) => [Number(k), people[slug]]),
]);
export const lineByK = Object.fromEntries(Object.values(lines).map((l) => [l.k, l]));

export const href = {
  person: (slug) => `/osoba/${slug}/`,
  family: (id) => `/rodina/${id}/`,
  line: (slug) => `/rod/${slug}/`,
  record: (key) => `/zdroj/${key}/`,
};

/** Sortable number from dates like "12. 5. 1811", "3/1867", "12/1790", "1797". */
export function dateKey(date) {
  const y = (date.match(/\d{4}/) || ['9999'])[0];
  const parts = date.replace(y, '').match(/\d+/g) || [];
  const [d, m] = parts.length >= 2 ? [parts[0], parts[1]] : [0, parts[0] || 0];
  return Number(y) * 10000 + Number(m) * 100 + Number(d);
}

export const genName = (g) =>
  ['východisková osoba', 'rodičia', 'prarodičia', 'praprarodičia'][g] ?? `${g}. generácia`;

export const statusClass = (st) => ({ doc: 'st-doc', prob: 'st-prob', fam: 'st-fam', mh: 'st-mh' })[st] ?? 'st-unk';

// ── Pomôcky pre vzhľad (redizajn 2026-12) ──────────────────────────────────────────────

/** Zmieša farbu s bielou (t = 0 pôvodná, 1 biela) – ako mix() v tools/fan_chart.py. */
export function mix(hex, t) {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  return '#' + c.map((v) => Math.round(v + (255 - v) * t).toString(16).padStart(2, '0')).join('').toUpperCase();
}

// Farby polí vejára – rovnaký výpočet ako fill() v tools/fan_chart.py (pri zmene tam zmeň aj tu).
const LIGHT = { 3: 0.0, 4: 0.18, 5: 0.32, 6: 0.44, 7: 0.55, 8: 0.64, 9: 0.72, 10: 0.78, 11: 0.82, 12: 0.85 };
const SIDE_COL = { 0: '#E9DFCF', 1: '#D6E2EC' };
export const EMPTY_COL = '#ECE8E0';
export const ROOT_COL = '#5B4A3A';
/** Farba osoby (podľa Kekuléovho čísla k) tak, ako ju ukazuje vejár. */
export function fanFill(k, st) {
  const g = Math.floor(Math.log2(k));
  if (!st || st === 'unk') return EMPTY_COL;
  if (g === 0) return ROOT_COL;
  if (g <= 2) return SIDE_COL[(k >> (g - 1)) & 1];
  const base = lineByK[k >> (g - 3)]?.color;
  if (!base) return EMPTY_COL;
  const c = mix(base, LIGHT[g] ?? 0.85);
  return st === 'prob' || st === 'mh' ? mix(c, 0.45) : c;
}
export const personFill = (p) => (p ? fanFill(p.k, p.st) : EMPTY_COL);
/** Svetlý odtieň farby rodu pre štítky. */
export const tint = (color) => mix(color, 0.55);

const NUM = ['nula', 'jedna', 'dve', 'tri', 'štyri', 'päť', 'šesť', 'sedem', 'osem', 'deväť', 'desať', 'jedenásť', 'dvanásť',
  'trinásť', 'štrnásť', 'pätnásť', 'šestnásť', 'sedemnásť', 'osemnásť', 'devätnásť', 'dvadsať'];
/** „Trinásť generácií“, „Tri generácie“, „Jedna generácia“. */
export function generationsTitle(n) {
  const w = NUM[n] ?? String(n);
  const word = n === 1 ? 'generácia' : n >= 2 && n <= 4 ? 'generácie' : 'generácií';
  return `${w.charAt(0).toUpperCase()}${w.slice(1)} ${word}`;
}

/** Druh zápisu: krátky popis a trieda farebného štítka. */
const KIND = {
  N: ['krst', 'k-n'], O: ['sobáš', 'k-o'], Z: ['úmrtie', 'k-z'], D: ['dokument', 'k-d'],
  J: ['iný prameň', 'k-j'], S: ['sčítanie ľudu', 'k-s'], I: ['register', 'k-i'],
};
export const kindLabel = (r) => KIND[r.kind]?.[0] ?? r.kindName;
export const kindClass = (r) => KIND[r.kind]?.[1] ?? 'k-d';

/** Riadok „* 14. 2. 1890 Holice čp. 112“ z horných údajov → { sym, label, date, place }. */
const EV = { '*': 'Narodenie', '~': 'Krst', '×': 'Sobáš', '†': 'Úmrtie', '▭': 'Pohreb' };
const DATE_RE = /^((?:asi |cca |≈ ?|pred |před |po |medzi |mezi )?(?:\d{1,2}\. ?)?(?:\d{1,2}\. ?|[IVX]+\/)?\d{4}(?:\s*[–-]\s*\d{4})?)\s*,?\s*(.*)$/;
export function parseEvent(line) {
  let s = String(line).trim();
  let sym;
  const pk = s.match(/^(pokřtěn|pohřben|pokrsten[ýá]|pochovan[ýá])[a]?\s+(.*)$/i);
  if (pk) { sym = /^pok/i.test(pk[1]) ? '~' : '▭'; s = pk[2]; } else {
    const m = s.match(/^([*~×†▭])\s*(.*)$/);
    if (!m) return null;
    sym = m[1]; s = m[2].trim();
  }
  // „× 2. 30. 9. 1749“ = druhý sobáš
  const o = s.match(/^(\d)\.\s+(?=\d{1,2}\.\s*\d{1,2}\.\s*\d{4})/);
  if (o) s = s.slice(o[0].length);
  const d = s.match(DATE_RE);
  // „mezi 4. 11. 1662 a 30. 7. 1675“ – rozpätie patrí celé do dátumu
  if (d && /^(mezi|medzi) /.test(d[1])) {
    const r = d[2].match(/^(a\s+(?:\d{1,2}\. ?)?(?:\d{1,2}\. ?|[IVX]+\/|[a-zäáčďéěíĺľňóôŕřšťúůýž]+ )?\d{4})\s*,?\s*(.*)$/);
    if (r) { d[1] += ' ' + r[1]; d[2] = r[2]; }
  }
  const label = o && sym === '×' ? `${o[1]}. sobáš` : EV[sym];
  return { sym, label, date: d ? d[1] : s, place: d ? d[2] : '' };
}

/** Prvý rok v texte (pre zoradenie). */
export const firstYear = (t) => Number((String(t).match(/\b1[0-9]\d\d\b/) || [0])[0]);
