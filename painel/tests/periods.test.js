import test from 'node:test';
import assert from 'node:assert/strict';
import { monthsBetween, yearsBetween, periodLabel } from '../src/analytics/periods.js';
import { listInWords, describeCaseTypes } from '../src/analytics/formatters.js';
import {
  buildMonthlySeries,
  buildAnnualFlowSeries,
  buildShareEvolution
} from '../src/analytics/market-analytics.js';
import { buildFirmEvolution, buildCnaeOverview, buildNaturezaSeries } from '../src/analytics/network-analytics.js';
import { buildMeetingsAnalytics, buildDurationAnalytics } from '../src/analytics/process-analytics.js';

test('a month range covers every month between the first and the last, across years', () => {
  assert.deepEqual(monthsBetween('2014-11', '2015-02'), ['2014-11', '2014-12', '2015-01', '2015-02']);
  assert.deepEqual(monthsBetween(undefined, undefined), []);
});

test('a year range covers every year between the first and the last', () => {
  assert.deepEqual(yearsBetween('2014', '2017'), ['2014', '2015', '2016', '2017']);
  assert.deepEqual(yearsBetween(undefined, undefined), []);
});

test('a period label names the first and last period, or the only one', () => {
  assert.equal(periodLabel(['2014', '2015', '2026']), '2014–2026');
  assert.equal(periodLabel(['2026']), '2026');
  assert.equal(periodLabel([]), '');
});

test('a list in words joins the last item with "e"', () => {
  assert.equal(listInWords(['AC Sumário', 'IA', 'PA']), 'AC Sumário, IA e PA');
  assert.equal(listInWords(['IA']), 'IA');
  assert.equal(listInWords([]), '');
});

test('the case types name the ritos that have cases and count the other classes', () => {
  const casesByType = { 'AC Sumário': 2, 'AC Ordinário': 0, IA: 1 };
  assert.equal(describeCaseTypes(casesByType, 3), 'AC Sumário, IA e 3 de outras classes');
  assert.equal(describeCaseTypes(casesByType, 1), 'AC Sumário, IA e 1 de outra classe');
  assert.equal(describeCaseTypes(casesByType, 0), 'AC Sumário e IA');
});

test('the monthly series starts at the first case and shows months without cases as zero', () => {
  const series = buildMonthlySeries(
    { a: { mes: '2014-03', total: 1 }, b: { mes: '2014-06', total: 2 } },
    [],
    []
  );
  assert.deepEqual(series.labels, ['2014-03', '2014-04', '2014-05', '2014-06']);
  assert.deepEqual(series.totals, [1, 0, 0, 2]);
  assert.equal(series.peakMonth, '2014-06');
  assert.equal(series.period, '2014-03–2014-06');
});

test('the annual flow keeps every year since the first case and marks only the year still being extracted', () => {
  const universo = { 2014: { ac_sumario: 1 }, 2016: { pa: 1 } };
  const partial = buildAnnualFlowSeries(universo, {}, [], '2016-05-01');
  assert.deepEqual(partial.years, ['2014', '2015', '2016*']);
  assert.deepEqual(partial.sumario, [1, 0, 0]);
  assert.deepEqual(partial.iapa, [0, 0, 1]);

  const closed = buildAnnualFlowSeries(universo, {}, [], '2026-12-10');
  assert.deepEqual(closed.years, ['2014', '2015', '2016']);
});

test('the share evolution keeps years before 2015', () => {
  const annual = { 2014: { n_processos: 2, atores: [{ ator: 'LCA', n: 1 }] } };
  const evolution = buildShareEvolution(annual, [], ['LCA']);
  assert.deepEqual(evolution.years, ['2014']);
  assert.deepEqual(evolution.series[0].data, [50]);
});

test('the firm evolution keeps years before 2016', () => {
  const evolution = buildFirmEvolution({ todos: { bases: { 2014: 1 }, series: { Banca: { 2014: { n: 1 } } } } });
  assert.deepEqual(evolution.years, ['2014']);
});

test('the sector trend spans the years the base has, not a fixed window', () => {
  const cnae = { x_todos: { linhas: [{ setor: 'Indústria', n: 2 }] } };
  const serie = { todos: { bases: { 2012: 2, 2014: 1 }, series: { Indústria: { 2012: 0.5, 2014: 1 } } } };
  const [sector] = buildCnaeOverview(cnae, serie, [], []);
  assert.deepEqual(sector.trend, [1, 0, 1]);
  assert.deepEqual(sector.trendYears, ['2012', '2013', '2014']);
});

test('the operation types keep years before 2018', () => {
  const series = buildNaturezaSeries({ 2010: { 'aquisição de controle': 1 } });
  assert.deepEqual(series.years, ['2010']);
});

test('the meeting rhythm keeps meetings before 2021 and fills months without meetings', () => {
  const meetings = buildMeetingsAnalytics(
    { documentos: [{ data: '2020-11-03', consultorias: ['LCA'] }, { data: '2021-01-20', consultorias: [] }] },
    ['LCA']
  );
  assert.deepEqual(meetings.monthly.months, ['2020-11', '2020-12', '2021-01']);
  assert.deepEqual(meetings.monthly.highlightCounts, [1, 0, 0]);
  assert.deepEqual(meetings.monthly.otherCounts, [0, 0, 1]);
});

test('complexity and DEE by year keep years before 2016', () => {
  const analytics = buildDurationAnalytics({}, { a: { ano: 2014, processo: 'p' } }, { por_ano: { 2015: 1 } }, [], []);
  assert.deepEqual(analytics.yearlyComplexDee.years, ['2014', '2015']);
  assert.deepEqual(analytics.yearlyComplexDee.complexSeries, [1, 0]);
  assert.deepEqual(analytics.yearlyComplexDee.deeSeries, [0, 1]);
});
