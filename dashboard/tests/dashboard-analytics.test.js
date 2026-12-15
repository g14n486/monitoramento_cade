import test from 'node:test';
import assert from 'node:assert/strict';
import { shortConsultancyName, caseTypeLabel, buildSparklinePoints, toCsvContent } from '../src/analytics/formatters.js';
import { computeTimingAnalysis, computeHighlightSummary, buildCompositionByStage } from '../src/analytics/market-analytics.js';
import { buildPartnershipMatrix } from '../src/analytics/network-analytics.js';

test('formats consultancy short names and case type labels consistently', () => {
  assert.equal(shortConsultancyName('Charles River Associates'), 'CRA');
  assert.equal(shortConsultancyName('Tendencias'), 'Tendências');
  assert.equal(shortConsultancyName('LCA'), 'LCA');
  assert.equal(caseTypeLabel('ac', 'sumario'), 'AC Sumário');
  assert.equal(caseTypeLabel('ac', 'ordinario'), 'AC Ordinário');
  assert.equal(caseTypeLabel('ia', ''), 'IA');
  assert.equal(caseTypeLabel('pa', null), 'PA');
});

test('computes real timing windows, medians, and buckets from casos dates', () => {
  const casos = [
    {
      processo: 'P1',
      data_autuacao: '2025-01-01',
      requerentes: ['Alpha S.A', 'Beta S.A'],
      entidades: [
        { ator: 'LCA', data_primeiro_registro: '2025-01-21', data_ultimo_registro: '2025-03-02' }, // entry 20, perm 40
        { ator: 'Ecoa', data_primeiro_registro: '2025-05-01', data_ultimo_registro: '2025-05-01' } // entry 120, perm 0
      ]
    },
    {
      processo: 'P2',
      data_autuacao: '2025-01-01',
      requerentes: ['Gamma S.A'],
      entidades: [
        { ator: 'LCA', data_primeiro_registro: '2025-09-08', data_ultimo_registro: '2026-01-16' } // entry 250, perm 130
      ]
    }
  ];

  const timing = computeTimingAnalysis(casos);
  assert.equal(timing.totalPairs, 3);
  assert.equal(timing.entryMedian, 120);
  assert.equal(timing.permanenceMedian, 40);
  assert.equal(timing.longTrackingCount, 2);
  assert.equal(timing.entryBuckets[0].count, 1); // 0-30
  assert.equal(timing.entryBuckets[1].count, 1); // 31-120
  assert.equal(timing.entryBuckets[3].count, 1); // >240
  assert.equal(timing.permanenceBuckets[0].count, 1); // 0d
  assert.equal(timing.permanenceBuckets[2].count, 1); // 31-120d
  assert.equal(timing.permanenceBuckets[3].count, 1); // >120d
});

test('deduplicates highlighted consultancy group across shared cases', () => {
  const casos = [
    { processo: 'P1', entidades: [{ ator: 'LCA', regra: 'P.autoria' }, { ator: 'Ecoa', regra: 'P.autoria' }] },
    { processo: 'P2', entidades: [{ ator: 'LCA', regra: 'P.autoria' }] },
    { processo: 'P3', entidades: [{ ator: 'Ecoa', regra: 'P.autoria' }] }
  ];
  const summary = computeHighlightSummary(casos, ['LCA', 'Ecoa'], 3);
  assert.equal(summary.cases, 3);
  assert.equal(summary.overlap, 1);
  assert.equal(summary.share, '100.0');
});

test('pins single highlighted consultancy to the first matrix column and computes firm gap', () => {
  const matrixData = {
    atores: ['LCA', 'Ecoa', 'Tendencias'],
    linhas: [
      { escritorio: 'BMA', celulas: [12, 4, 5], mesmo_lado: [10, 2, 3] },
      { escritorio: 'Mattos Filho', celulas: [6, 3, 2], mesmo_lado: [5, 2, 1] }
    ]
  };
  const firmsData = {
    linhas: [
      { escritorio: 'BMA', processos: 900, com_parecer: 50, taxa_parecer: 0.055, com_lca: 12 },
      { escritorio: 'Mattos Filho', processos: 800, com_parecer: 30, taxa_parecer: 0.0375, com_lca: 6 }
    ]
  };

  const result = buildPartnershipMatrix(matrixData, firmsData, 'same_side', ['Ecoa']);
  assert.equal(result.displayCols[0], 'Ecoa');
  assert.equal(result.topRows[0].firm, 'BMA');
  assert.equal(result.topRows[0].values.Ecoa, 2);
  assert.equal(result.topRows[0].gap, 46); // 50 com_parecer - 4 celulas for Ecoa
});

test('builds valid SVG sparkline points and RFC-escaped semicolon CSV', () => {
  const points = buildSparklinePoints([10, 20, 30]);
  assert.equal(points.split(' ').length, 3);

  const csv = toCsvContent([{ name: 'A "B"', count: 42 }], ['name', 'count']);
  assert.ok(csv.startsWith('\uFEFFname;count\n'));
  assert.ok(csv.includes('"A ""B""";"42"'));
});

test('the situation composition adds the proven situations of each class over the years', () => {
  const composition = buildCompositionByStage({
    2025: { ac_ordinario: { encerrado: 2, em_tramitacao: 0, sem_prova: 1 } },
    2026: { ac_ordinario: { encerrado: 1, em_tramitacao: 3, sem_prova: 0 } }
  });
  assert.deepEqual(composition.find(c => c.label === 'AC Ordinário'), { label: 'AC Ordinário', encerrado: 3, tramitacao: 3, semProva: 1 });
  assert.deepEqual(composition.find(c => c.label === 'PA'), { label: 'PA', encerrado: 0, tramitacao: 0, semProva: 0 });
});
