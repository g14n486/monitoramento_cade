import test from 'node:test';
import assert from 'node:assert/strict';
import {
  parseCaseParties,
  classifyPartyMatch,
  findRelatedActiveCases,
  buildCaseTimeline
} from '../src/analytics/case-timeline.js';

test('parseCaseParties preserves corporate suffixes and extracts third-party note', () => {
  const parsed = parseCaseParties({
    tipo: 'AC Ordinário',
    partes: 'American Airlines, Inc.; Azul S.A. (Terceiros: Abra; IBCI; IPSConsumo)',
    escritorio: 'Figueiredo & Velloso; Levy & Salomão',
    consultoria: 'LCA'
  });

  assert.equal(parsed.isVersus, false);
  assert.equal(parsed.isSplit, true);
  assert.equal(parsed.left[0].name, 'American Airlines, Inc.');
  assert.deepEqual(parsed.left[0].firms, ['Figueiredo & Velloso']);
  assert.deepEqual(parsed.left[0].consultancies, ['LCA']);
  assert.equal(parsed.right[0].name, 'Azul S.A.');
  assert.deepEqual(parsed.right[0].firms, ['Levy & Salomão']);
  assert.equal(parsed.thirdParties, 'Abra; IBCI; IPSConsumo');
});

test('parseCaseParties keeps internal conjunctions in corporate names and splits versus disputes', () => {
  const parsed = parseCaseParties({
    tipo: 'IA',
    partes: 'Flash Tecnologia e Instituição de Pagamento Ltda., Swile do Brasil S.A. × Alelo, VR Benefícios e Serviços',
    escritorio: 'BMA Advogados; Berardo Advogados',
    consultoria: 'LCA'
  });

  assert.equal(parsed.isVersus, true);
  assert.equal(parsed.isSplit, false);
  assert.deepEqual(parsed.left.map(entry => entry.name), [
    'Flash Tecnologia e Instituição de Pagamento Ltda.',
    'Swile do Brasil S.A.'
  ]);
  assert.deepEqual(parsed.right.map(entry => entry.name), [
    'Alelo',
    'VR Benefícios e Serviços'
  ]);
});

test('parseCaseParties honors explicit representacao map when provided', () => {
  const parsed = parseCaseParties({
    tipo: 'IA',
    partes: 'Flash × Alelo',
    representacao: {
      left: [{ name: 'Flash', firms: ['VMCA'], consultancies: [] }],
      right: [{ name: 'Alelo', firms: ['BMA'], consultancies: ['LCA'] }]
    }
  });

  assert.equal(parsed.isVersus, true);
  assert.equal(parsed.left[0].firms[0], 'VMCA');
  assert.equal(parsed.right[0].consultancies[0], 'LCA');
});

test('classifyPartyMatch matches ignoring accents and case and reports side', () => {
  const caseRecord = {
    processo: '08700.004868/2024-89',
    classe: 'ia',
    partes: ['ABRASEL Nacional', 'Alelo S.A.'],
    partes_texto: 'ABRASEL Nacional × Alelo S.A.'
  };

  const matchRight = classifyPartyMatch('alelo s.a.', caseRecord);
  assert.deepEqual(matchRight, { role: 'Representada', side: 'Representada', isPassiveSide: true });

  const matchLeft = classifyPartyMatch('Abrasel Nacional', caseRecord);
  assert.deepEqual(matchLeft, { role: 'Representante', side: 'Representante', isPassiveSide: false });

  assert.equal(classifyPartyMatch('Empresa Inexistente', caseRecord), null);
});

test('findRelatedActiveCases returns only active cases distinct from current case', () => {
  const currentParsed = parseCaseParties({
    tipo: 'IA',
    partes: 'Flash Tecnologia × Alelo'
  });
  const candidates = [
    { processo: '08700.002228/2024-34', classe: 'ia', status: 'Em tramitação', partes: ['Flash Tecnologia', 'Alelo'] },
    { processo: '08700.004868/2024-89', classe: 'ia', status: 'Em tramitação', partes: ['ABRASEL', 'Alelo'], data_autuacao: '2024-07-18', setores: ['Serviços Financeiros'] },
    { processo: '08700.009999/2023-01', classe: 'ac', rito: 'ordinario', status: 'Julgado', partes: ['Alelo', 'Outra'] }
  ];

  const related = findRelatedActiveCases('08700.002228/2024-34', currentParsed, candidates, new Set());
  assert.equal(related.length, 1);
  assert.equal(related[0].row.processo, '08700.004868/2024-89');
  assert.equal(related[0].matchedParties[0].name, 'Alelo');
});

const PUBLISHED_CASE = {
  processo: '08700.000726/2021-08',
  tipo: 'AC Ordinário',
  autuacao: '2021-02-08',
  partes: 'Claro S.A.; TIM S A',
  setor: 'Informação e comunicação',
  status: 'Em tramitação',
  complexo: true,
  dee: true,
  consultoria: 'LCA Consultores'
};

const PUBLISHED_DOSSIER = {
  processo: PUBLISHED_CASE.processo,
  indexed_documents: 523,
  ultimo_andamento_em: '2026-10-27T10:54:00',
  ultimo_andamento_unidade: 'CGAA4',
  etapas: [
    { ordem: 1, title: 'Autuação', orgao: 'SG', desc: 'Registro do processo.', date: '2021-02-08', status: 'alcancada', base: 'direto', unit: 'PROTOCOLO', docs: [] },
    { ordem: 2, title: 'Edital publicado', orgao: 'SG', desc: 'Edital no DOU.', date: '2021-03-30', status: 'alcancada', base: 'indicio', unit: 'CGAA4', docs: ['SEI 0901'] },
    { ordem: 3, title: 'Parecer da SG', orgao: 'SG', desc: 'Parecer final.', date: null, status: 'sem_registro', base: null, unit: null, docs: [] }
  ],
  andamentos: [
    { data: '2026-10-27T10:54:00', unidade: 'CGAA4', descricao: 'Processo recebido na unidade' },
    { data: '2021-02-08T09:00:00', unidade: 'PROTOCOLO', descricao: 'Processo público gerado' }
  ]
};

const PUBLISHED_DOCUMENTS = [
  { sei: '0900', titulo: 'Formulário de notificação', category: 'Peça inicial', data: '2021-02-08', unidade: 'PROTOCOLO', url: 'https://sei.example/0900' },
  { sei: '0950', titulo: 'Parecer econômico', category: 'Parecer econômico', data: '2021-04-28', unidade: 'PROTOCOLO', url: 'https://sei.example/0950' },
  { sei: '0960', titulo: 'Despacho de encaminhamento', category: 'Despacho', data: '2021-05-02', unidade: 'CGAA4', url: 'https://sei.example/0960' }
];

function publishedTracking(overrides = {}) {
  return buildCaseTimeline({
    caseRow: PUBLISHED_CASE,
    rawCase: PUBLISHED_DOSSIER,
    documents: PUBLISHED_DOCUMENTS,
    deeSet: new Set(),
    ...overrides
  });
}

test('the stages shown are the published ones: reached with their date, or without record, never estimated', () => {
  const tracking = publishedTracking();
  assert.deepEqual(tracking.steps.map(s => [s.title, s.status, s.date]), [
    ['Autuação', 'done', '2021-02-08'],
    ['Edital publicado', 'done', '2021-03-30'],
    ['Parecer da SG', 'pending', 'Sem registro']
  ]);
  assert.equal(tracking.reachedCount, 2);
  assert.equal(tracking.summaryText, '2 de 3 etapas com registro');
  assert.equal(tracking.currentStageTitle, 'Edital publicado');
});

test('a case without published stages shows none instead of a template', () => {
  const tracking = publishedTracking({ rawCase: { ...PUBLISHED_DOSSIER, etapas: [] } });
  assert.deepEqual(tracking.steps, []);
  assert.equal(tracking.summaryText, 'Sem etapas registradas');
  assert.equal(tracking.currentStageTitle, '—');
});

test('the movements are the SEI ones; none are made up from document dates', () => {
  const tracking = publishedTracking();
  assert.deepEqual(tracking.andamentos[0], { date: '2026-10-27T10:54:00', unit: 'CGAA4', desc: 'Processo recebido na unidade' });
  assert.equal(tracking.lastUpdate, '2026-10-27T10:54:00');
  assert.equal(tracking.currentLocation, 'CGAA4');
  const without = publishedTracking({ rawCase: { ...PUBLISHED_DOSSIER, andamentos: [], ultimo_andamento_em: null, ultimo_andamento_unidade: null } });
  assert.deepEqual(without.andamentos, []);
  assert.equal(without.currentLocation, '—');
});

test('what was not read comes empty, and the attention points are only facts of the record', () => {
  const tracking = publishedTracking();
  assert.equal(tracking.conduct.summary, '');
  assert.equal(tracking.conduct.relevantMarket, '');
  assert.equal(tracking.initialFiling.arguments, '');
  assert.equal(tracking.initialFiling.requests, '');
  assert.equal(publishedTracking({ caseRow: { ...PUBLISHED_CASE, resumo: 'Compra de ativos' } }).conduct.summary, 'Compra de ativos');
  assert.equal(tracking.initialFiling.sei, '0900');
  assert.deepEqual(tracking.cadeConcerns.map(c => c.badge), ['Complexidade', 'Atuação DEE', 'Parecer Econômico']);
  const plain = publishedTracking({ caseRow: { ...PUBLISHED_CASE, complexo: null, dee: false, consultoria: '-' } });
  assert.deepEqual(plain.cadeConcerns, []);
});

test('documents keep the published category and the substantive ones come first', () => {
  const tracking = publishedTracking();
  assert.deepEqual(tracking.relevantDocs.map(d => [d.sei, d.category, d.relevance]), [
    ['0900', 'Peça inicial', 'Alta'],
    ['0950', 'Parecer econômico', 'Alta'],
    ['0960', 'Despacho', 'Média']
  ]);
  assert.equal(tracking.protocolosCount, 523);
});

test('a party listed without a side is a plain party, not a guessed representante or representada', () => {
  const caseRecord = { processo: 'P', classe: 'ia', partes: ['ABRASEL Nacional', 'Alelo S.A.', 'Outra', 'Mais Uma'] };
  for (const name of ['ABRASEL Nacional', 'Mais Uma']) {
    assert.deepEqual(classifyPartyMatch(name, caseRecord), { role: 'Parte', side: 'Parte', isPassiveSide: false });
  }
});
