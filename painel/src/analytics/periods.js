// Time axes follow the data: they start at the first period the base has and end at the last,
// with the periods in between shown as zero instead of being skipped.

export function monthsBetween(first, last) {
  if (!first || !last) return [];
  const months = [];
  let [year, month] = first.split('-').map(Number);
  const [lastYear, lastMonth] = last.split('-').map(Number);
  while (year < lastYear || (year === lastYear && month <= lastMonth)) {
    months.push(`${year}-${String(month).padStart(2, '0')}`);
    month += 1;
    if (month > 12) {
      month = 1;
      year += 1;
    }
  }
  return months;
}

export function yearsBetween(first, last) {
  if (!first || !last) return [];
  const years = [];
  for (let year = Number(first); year <= Number(last); year += 1) years.push(String(year));
  return years;
}

export function yearsSpanning(keys) {
  const sorted = keys.map(String).sort();
  return yearsBetween(sorted[0], sorted[sorted.length - 1]);
}

export function periodLabel(periods) {
  if (!periods.length) return '';
  const first = periods[0];
  const last = periods[periods.length - 1];
  return first === last ? first : `${first}–${last}`;
}
