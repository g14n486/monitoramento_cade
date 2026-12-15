import test from 'node:test';
import assert from 'node:assert/strict';
import { buildCompanyProfile, filterCompanyCases } from '../src/analytics/company-profile.js';

test('buildCompanyProfile aggregates metrics, representation and highlights from case records', () => {
  const records = [
    {
      processo: '08700.000100/2025-10',
      classe: 'ac',
      rito: 'ordinario',
      data_autuacao: '2025-03-01',
      partes: ['Alelo S.A.', 'VR Benefícios'],
      escritorios: ['BMA', 'Mattos Filho'],
      consultorias: ['LCA'],
      setores: ['Serviços Financeiros'],
      status: 'Em tramitação',
      duracao_dias: 120,
      declarado_complexo: true
    },
    {
      processo: '08700.000200/2024-20',
      classe: 'ac',
      rito: 'sumario',
      data_autuacao: '2024-05-10',
      partes: ['Outra Empresa', 'Alelo S.A.'],
      escritorios: ['Pinheiro Neto'],
      consultorias: [],
      setores: ['Serviços Financeiros'],
      status: 'Julgado',
      duracao_dias: 20,
      declarado_complexo: false
    }
  ];

  const profile = buildCompanyProfile('Alelo S.A.', records, {
    deeSet: new Set(['08700.000100/2025-10']),
    meetingProcessNumbers: new Set(['08700.000100/2025-10']),
    isConsultancyInHighlight: name => name === 'LCA'
  });

  assert.equal(profile.name, 'Alelo S.A.');
  assert.equal(profile.totalCases, 2);
  assert.equal(profile.activeCount, 1);
  assert.equal(profile.decidedCount, 1);
  assert.equal(profile.complexCount, 1);
  assert.equal(profile.deeCount, 1);
  assert.equal(profile.meetingCount, 1);
  assert.equal(profile.withEconCount, 1);
  assert.equal(profile.highlightCount, 1);
  assert.equal(profile.econPct, '50.0');
  assert.equal(profile.avgDuration, 70);
  assert.equal(profile.primarySector, 'Serviços Financeiros');
  assert.deepEqual(profile.firms, ['BMA', 'Mattos Filho', 'Pinheiro Neto']);
  assert.deepEqual(profile.consultancies, ['LCA']);
  assert.equal(profile.highlights.length, 3);
});

test('filterCompanyCases filters by status and search query', () => {
  const cases = [
    { processo: 'P1', tipo: 'AC Ordinário', partes: 'Alelo × Flash', escritorio: 'BMA', consultoria: 'LCA', status: 'Em tramitação' },
    { processo: 'P2', tipo: 'AC Sumário', partes: 'Alelo / Outra', escritorio: 'Lefosse', consultoria: '-', status: 'Julgado' }
  ];

  assert.equal(filterCompanyCases(cases, { statusFilter: 'active', query: '' }).length, 1);
  assert.equal(filterCompanyCases(cases, { statusFilter: 'decided', query: '' }).length, 1);
  assert.equal(filterCompanyCases(cases, { statusFilter: 'all', query: 'flash' }).length, 1);
  assert.equal(filterCompanyCases(cases, { statusFilter: 'all', query: 'inexistente' }).length, 0);
});

test('a case without proof of closing counts as neither active nor decided', () => {
  const profile = buildCompanyProfile('Alelo S.A.', [
    { processo: 'P1', classe: 'ac', rito: 'sumario', partes: ['Alelo S.A.'], status: 'Sem prova de encerramento' },
    { processo: 'P2', classe: 'ac', rito: 'sumario', partes: ['Alelo S.A.'], status: 'Encerrado', duracao_dias: 30 }
  ]);
  assert.equal(profile.activeCount, 0);
  assert.equal(profile.decidedCount, 1);
  assert.equal(profile.unprovenCount, 1);
});

test('the profile states only what the records show: no invented sector, rito, role or duration', () => {
  const profile = buildCompanyProfile('AMBEV S.A.', [
    { processo: 'P1', classe: 'tcc', rito: '', partes: ['AMBEV S.A.', 'Ademir'], setores: [], status: 'Encerrado' }
  ]);
  assert.equal(profile.primarySector, null);
  assert.equal(profile.avgDuration, null);
  assert.equal(profile.dominantRole, 'Parte (1)');
  assert.equal(profile.overviewText, 'AMBEV S.A. aparece em 1 processo da base do CADE.');
  const text = JSON.stringify(profile.highlights);
  assert.doesNotMatch(text, /Setor Geral|N\/D|Não identificado|null|undefined|0 dias/);
});

test('without any case record there is no profile to show', () => {
  assert.equal(buildCompanyProfile('Alelo S.A.', []), null);
});
