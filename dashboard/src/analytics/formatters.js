export const normalize = value => String(value ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

const SHORT_NAME_MAP = new Map([
  ['charles river associates', 'CRA'],
  ['go associados', 'GO'],
  ['carlos ragazzo', 'C. Ragazzo'],
  ['ferres economia', 'Ferres'],
  ['cristiane alkmin', 'C. Alkmin'],
  ['m&a consultoria economica', 'M&A'],
  ['tendencias', 'Tendências'],
  ['marcio de oliveira junior', 'M. Oliveira Jr.'],
  ['arthur barrionuevo', 'A. Barrionuevo'],
  ['cristiano aguiar de oliveira', 'C. Aguiar'],
  ['paulo springer de freitas', 'P. Springer']
]);

const DISPLAY_NAME_MAP = new Map([
  ['tendencias', 'Tendências'],
  ['m&a consultoria economica', 'M&A Consultoria Econômica'],
  ['marcio de oliveira junior', 'Márcio de Oliveira Jr.']
]);

export function displayConsultancyName(name) {
  if (!name) return '';
  return DISPLAY_NAME_MAP.get(normalize(name)) || name;
}

export function shortConsultancyName(name) {
  if (!name) return '';
  return SHORT_NAME_MAP.get(normalize(name)) || displayConsultancyName(name);
}

// The names in the base are the collected ones ("LCA Consultores"); the dashboard highlights by short name ("LCA"). A name
// matches when, accents and case aside, it equals the other or begins it as whole words.
export function namesMatch(a, b) {
  const [x, y] = [normalize(a).trim(), normalize(b).trim()];
  if (!x || !y) return false;
  return x === y || x.startsWith(y + ' ') || y.startsWith(x + ' ');
}

export function isNameInList(name, list) {
  return list.some(item => namesMatch(name, item));
}

export function caseTypeLabel(classe, rito) {
  const cls = String(classe || '').toLowerCase();
  const rt = String(rito || '').toLowerCase();
  if (cls === 'ac' && rt === 'ordinario') return 'AC Ordinário';
  if (cls === 'ac' && rt === 'sumario') return 'AC Sumário';
  if (cls === 'ia') return 'IA';
  if (cls === 'pa') return 'PA';
  return cls ? cls.toUpperCase() : '—';
}

export function medianOf(values) {
  const sorted = values.filter(v => Number.isFinite(v)).sort((a, b) => a - b);
  if (!sorted.length) return 0;
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[mid]
    : (sorted[mid - 1] + sorted[mid]) / 2;
}

export function buildSparklinePoints(values, width = 64, height = 20) {
  if (!Array.isArray(values) || values.length < 2) return `0,${height / 2} ${width},${height / 2}`;
  const max = Math.max(...values);
  const min = Math.min(...values);
  const span = Math.max(1, max - min);
  return values
    .map((val, idx) => {
      const x = (idx / (values.length - 1)) * width;
      const y = (height - 2) - ((val - min) / span) * (height - 4);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
}

export function toCsvContent(rows, columns) {
  const header = columns.join(';');
  const body = (rows || [])
    .map(row => columns.map(col => `"${String(row?.[col] ?? '').replace(/"/g, '""')}"`).join(';'))
    .join('\n');
  return `\uFEFF${header}\n${body}`;
}

export function listInWords(items) {
  if (items.length <= 1) return items.join('');
  return `${items.slice(0, -1).join(', ')} e ${items[items.length - 1]}`;
}

// The case types the base holds, in words: the four ritos with cases, then the cases of other classes.
export function describeCaseTypes(casesByType, casesOfOtherClasses) {
  const types = Object.entries(casesByType || {})
    .filter(([, cases]) => cases > 0)
    .map(([type]) => type);
  if (casesOfOtherClasses > 0) {
    types.push(`${casesOfOtherClasses} de ${casesOfOtherClasses === 1 ? 'outra classe' : 'outras classes'}`);
  }
  return listInWords(types);
}
