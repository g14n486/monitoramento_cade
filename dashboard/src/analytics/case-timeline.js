import { normalize } from './formatters.js';
import { mapCaseRecordToRow } from './case-archive-filters.js';

function splitListValues(rawValue) {
  if (Array.isArray(rawValue)) return rawValue.map(v => String(v || '').trim()).filter(Boolean);
  return String(rawValue || '')
    .split(/[;,]\s*/)
    .map(v => v.trim())
    .filter(v => v && v !== '-' && v !== '—');
}

function stripThirdPartiesNote(rawStr) {
  const raw = String(rawStr || '');
  const match = raw.match(/\(([^)]*terceir[^)]*)\)/i);
  return {
    main: raw.replace(/\s*\([^)]*terceir[^)]*\)/ig, '').trim(),
    thirdParties: match ? match[1].replace(/^terceiros?\s*:\s*/i, '').trim() : ''
  };
}

function extractPartyEntries(rawStr, repMap = {}) {
  if (!rawStr) return [];
  const { main } = stripThirdPartiesNote(rawStr);
  const protectedStr = main
    .replace(/,\s*(Inc\.?|S\.L\.?|Ltda\.?|S\.A\.?)/gi, '###COMMA###$1')
    .replace(/\s+\be\b\s+(?=(?:Investimentos|Servi[cç]os|Institui[cç][aã]o|Participa[cç][oõ]es|Com[eé]rcio|Tecnologia|Energia|Portos|Bebidas|M[ií]dia|Alimentos|Balc[aã]o))/gi, '###AND###');

  const parts = protectedStr
    .split(/\s*(?:\/|;|,|\+|\n)\s*/i)
    .map(p => p.replace(/###COMMA###/g, ', ').replace(/###AND###/g, ' e ').trim())
    .filter(p => p && p.length > 1 && p.toLowerCase() !== 'cade');

  const seen = new Set();
  return parts
    .filter(part => {
      const key = normalize(part);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .map(name => {
      const rep = repMap[name] || {};
      return {
        name,
        firms: rep.firms || [],
        consultancies: rep.consultancies || []
      };
    });
}

function buildPartyEntriesFromList(list, firms, consultancies, isVersus) {
  const midpoint = Math.ceil(list.length / 2);
  const left = list.slice(0, midpoint).map((name, idx) => ({
    name,
    firms: idx === 0 && !isVersus ? firms.slice(0, 1) : [],
    consultancies: idx === 0 && !isVersus ? consultancies : []
  }));
  const right = list.slice(midpoint).map((name, idx) => ({
    name,
    firms: idx === 0 ? (isVersus ? firms : firms.slice(1)) : [],
    consultancies: idx === 0 && isVersus ? consultancies : []
  }));
  return { left, right };
}

export function parseCaseParties(caseRow) {
  if (!caseRow) return { isVersus: false, isSplit: false, left: [], right: [], thirdParties: '' };

  const { main, thirdParties } = stripThirdPartiesNote(caseRow.partes || '');
  if (caseRow.representacao) {
    const isVersus = /\s[x×]\s/i.test(caseRow.partes || '') || caseRow.tipo === 'IA' || caseRow.tipo === 'PA';
    return {
      isVersus,
      isSplit: !isVersus,
      left: caseRow.representacao.left || [],
      right: caseRow.representacao.right || [],
      thirdParties
    };
  }

  const defaultFirms = splitListValues(caseRow.escritoriosList?.length ? caseRow.escritoriosList : caseRow.escritorio);
  const defaultCons = splitListValues(caseRow.consultoriasList?.length ? caseRow.consultoriasList : caseRow.consultoria);

  if (/\s[x×]\s/i.test(main)) {
    const [leftRaw, ...rest] = main.split(/\s[x×]\s/i);
    const rightRaw = rest.join(' × ');
    const leftEntries = extractPartyEntries(leftRaw);
    const rightNames = extractPartyEntries(rightRaw);
    const rightMap = {};
    rightNames.forEach((entry, idx) => {
      rightMap[entry.name] = {
        firms: idx === 0 ? defaultFirms : [],
        consultancies: idx === 0 ? defaultCons : []
      };
    });
    return {
      isVersus: true,
      isSplit: false,
      left: leftEntries,
      right: extractPartyEntries(rightRaw, rightMap),
      thirdParties
    };
  }

  if (/\s\/\s|;\s*/.test(main)) {
    const halves = /\s\/\s/.test(main) ? main.split(/\s\/\s/) : main.split(/;\s*/);
    if (halves.length >= 2) {
      const isVersus = caseRow.tipo === 'IA' || caseRow.tipo === 'PA';
      const leftEntries = extractPartyEntries(halves[0]);
      const rightEntries = extractPartyEntries(halves.slice(1).join('; '));
      if (!isVersus && leftEntries.length) {
        leftEntries[0].firms = defaultFirms.slice(0, 1);
        leftEntries[0].consultancies = defaultCons;
      }
      if (rightEntries.length) {
        rightEntries[0].firms = isVersus ? defaultFirms : defaultFirms.slice(1);
        if (isVersus) rightEntries[0].consultancies = defaultCons;
      }
      return { isVersus, isSplit: !isVersus, left: leftEntries, right: rightEntries, thirdParties };
    }
  }

  const list = Array.isArray(caseRow.partesList) ? caseRow.partesList.filter(Boolean) : [];
  if (list.length >= 2) {
    const isVersus = caseRow.tipo === 'IA' || caseRow.tipo === 'PA';
    const { left, right } = buildPartyEntriesFromList(list, defaultFirms, defaultCons, isVersus);
    return { isVersus, isSplit: !isVersus, left, right, thirdParties };
  }

  return { isVersus: false, isSplit: false, left: [], right: [], thirdParties };
}

export function classifyPartyMatch(partyName, rawCase) {
  const target = normalize(partyName);
  if (!target || !rawCase) return null;

  if (rawCase.representacao) {
    const inLeft = (rawCase.representacao.left || []).some(e => normalize(e.name).includes(target) || target.includes(normalize(e.name)));
    const inRight = (rawCase.representacao.right || []).some(e => normalize(e.name).includes(target) || target.includes(normalize(e.name)));
    if (inLeft) return { role: 'Representante', side: 'Representante', isPassiveSide: false };
    if (inRight) return { role: 'Representada', side: 'Representada', isPassiveSide: true };
  }

  // Only a written "A × B" tells the sides; a list of parties is alphabetical and tells none.
  const rawText = String(rawCase.partes_texto || (typeof rawCase.partes === 'string' ? rawCase.partes : ''));
  if (/\s[x×]\s/i.test(rawText)) {
    const [leftRaw, ...rest] = rawText.split(/\s[x×]\s/i);
    if (normalize(leftRaw).includes(target)) return { role: 'Representante', side: 'Representante', isPassiveSide: false };
    if (normalize(rest.join(' ')).includes(target)) return { role: 'Representada', side: 'Representada', isPassiveSide: true };
  }

  const partsList = Array.isArray(rawCase.partes) ? rawCase.partes : [rawText];
  if (!partsList.some(item => normalize(item).includes(target))) return null;
  // The record lists the parties without their side, so the role is not known.
  return { role: 'Parte', side: 'Parte', isPassiveSide: false };
}

function isCaseActive(rawCase) {
  const status = normalize(rawCase?.status || '');
  const situacao = normalize(rawCase?.situacao || '');
  if (status.includes('tramit')) return true;
  if (status.includes('julgado') || status.includes('transitado') || status.includes('encerrado')) return false;
  return situacao !== 'julgado' && situacao !== 'transitado_em_julgado';
}

export function findRelatedActiveCases(currentProcessNumber, parsedParties, candidateRecords, deeSet = new Set()) {
  if (!currentProcessNumber || !parsedParties) return [];
  const partyNames = Array.from(new Set(
    [...(parsedParties.left || []), ...(parsedParties.right || [])]
      .map(entry => entry.name)
      .filter(Boolean)
  ));
  if (!partyNames.length) return [];

  const results = [];
  for (const raw of candidateRecords || []) {
    if (!raw?.processo || raw.processo === currentProcessNumber || !isCaseActive(raw)) continue;
    const matchedParties = [];
    for (const name of partyNames) {
      const match = classifyPartyMatch(name, raw);
      if (match) matchedParties.push({ name, ...match });
    }
    if (matchedParties.length > 0) {
      results.push({ row: mapCaseRecordToRow(raw, deeSet), matchedParties });
    }
  }
  return results;
}

// What the dossier shows comes from the screen tables of the consolidated base (tela_*, contract 3): stages reached with their date and proof, or without
// record; the SEI movements; documents with the category the consolidation gave them. Nothing is estimated from keywords,
// and what nobody read (the conduct, the arguments of the initial filing) comes empty, so the dossier leaves it out.
const SUBSTANTIVE_CATEGORIES = new Set(['Peça inicial', 'Parecer econômico', 'Parecer', 'Nota técnica', 'Decisão', 'Acordo']);
const STEP_STATUS = Object.freeze({ alcancada: 'done', sem_registro: 'pending' });

export function normalizeDossierDocument(doc, fallbackUrl = '') {
  const title = doc?.titulo || doc?.tipo || 'Documento SEI';
  const category = doc?.category || 'Não classificado';
  return {
    sei: String(doc?.sei || '—').replace(/^SEI\s*/i, ''),
    title,
    titulo: title,
    tipo: doc?.tipo || category,
    category,
    relevance: SUBSTANTIVE_CATEGORIES.has(category) ? 'Alta' : 'Média',
    date: doc?.data || '',
    unit: doc?.unidade || '—',
    url: doc?.url || doc?.documento_url || fallbackUrl || '#'
  };
}

function mergeNormalizedDocuments(documents, meetingDocuments, processNumber, fallbackUrl) {
  const merged = [];
  const seen = new Set();
  const addDoc = doc => {
    const norm = normalizeDossierDocument(doc, fallbackUrl);
    const key = `${norm.sei}:${normalize(norm.title)}`;
    if (seen.has(key)) return;
    seen.add(key);
    merged.push(norm);
  };
  for (const doc of documents || []) addDoc(doc);
  for (const meeting of meetingDocuments || []) {
    if (meeting?.processo === processNumber) addDoc({ ...meeting, category: 'Reunião' });
  }
  return merged;
}

function publishedSteps(rawCase) {
  return (rawCase?.etapas || []).map(stage => ({
    title: stage.title,
    unit: stage.unit || stage.orgao || '—',
    status: STEP_STATUS[stage.status] || 'pending',
    date: stage.date || 'Sem registro',
    desc: stage.desc || '',
    docs: stage.docs || []
  }));
}

function latestReachedStep(rawCase, steps) {
  const reached = (rawCase?.etapas || [])
    .map((stage, idx) => ({ stage, step: steps[idx] }))
    .filter(({ stage }) => stage.date)
    .sort((a, b) => b.stage.date.localeCompare(a.stage.date) || b.stage.ordem - a.stage.ordem);
  return reached[0]?.step || null;
}

function publishedMovements(rawCase) {
  return (rawCase?.andamentos || []).map(ev => ({ date: ev.data || '—', unit: ev.unidade || '—', desc: ev.descricao || '' }));
}

function recordedFacts(caseRow, docs, hasDee) {
  const facts = [];
  if (caseRow.complexo === true) {
    facts.push({ level: 'high', badge: 'Complexidade', title: 'Declaração de complexidade', desc: 'Há declaração de complexidade registrada no processo.' });
  }
  if (hasDee) {
    facts.push({ level: 'high', badge: 'Atuação DEE', title: 'Departamento de Estudos Econômicos', desc: 'O DEE consta dos andamentos ou é autor de documento do processo.' });
  }
  if (caseRow.terceiro === true) {
    facts.push({ level: 'medium', badge: 'Terceiro Interessado', title: 'Terceiro interessado', desc: 'Há terceiro interessado habilitado no processo.' });
  }
  if (caseRow.consultoria && caseRow.consultoria !== '-') {
    facts.push({ level: 'info', badge: 'Parecer Econômico', title: `Assessoria econômica (${caseRow.consultoria})`, desc: 'Documento do processo liga a consultoria a uma das partes.' });
  }
  const meetings = docs.filter(d => d.category === 'Reunião').length;
  if (meetings) {
    facts.push({ level: 'info', badge: 'Reuniões', title: `${meetings} lista(s) de presença`, desc: 'Listas de presença de reuniões juntadas ao processo.' });
  }
  return facts;
}

export function buildCaseTimeline({ caseRow, rawCase = null, documents = [], meetingDocuments = [], deeSet = new Set() }) {
  if (!caseRow) return null;

  const fallbackUrl = caseRow.processo_url || rawCase?.processo_url || '';
  const docs = mergeNormalizedDocuments(documents, meetingDocuments, caseRow.processo, fallbackUrl);
  const isAC = String(caseRow.tipo || '').startsWith('AC');
  const hasDee = Boolean(caseRow.dee || deeSet.has(caseRow.processo));
  const steps = publishedSteps(rawCase);
  const reachedCount = steps.filter(s => s.status === 'done').length;
  const latest = latestReachedStep(rawCase, steps);
  const andamentos = publishedMovements(rawCase);
  const firstDocument = [...docs].filter(d => d.date).sort((a, b) => a.date.localeCompare(b.date))[0];
  const initialDoc = docs.find(d => d.category === 'Peça inicial') || firstDocument;
  const relevantDocs = [...docs].sort((a, b) => (a.relevance === b.relevance ? 0 : a.relevance === 'Alta' ? -1 : 1));
  const currentUnit = rawCase?.ultimo_andamento_unidade || andamentos[0]?.unit || '—';

  return {
    summaryText: steps.length ? `${reachedCount} de ${steps.length} etapas com registro` : 'Sem etapas registradas',
    reachedCount,
    reachedPct: steps.length ? Math.round((reachedCount / steps.length) * 100) : 0,
    currentUnit,
    currentLocation: currentUnit,
    currentStageTitle: latest?.title || '—',
    currentStageDesc: latest ? `${latest.desc} Registrada em ${latest.date}.`.trim() : 'Nenhuma etapa com registro.',
    lastUpdate: rawCase?.ultimo_andamento_em || andamentos[0]?.date || '—',
    protocolosCount: Number(rawCase?.indexed_documents ?? caseRow.n_documentos ?? docs.length),
    andamentosCount: andamentos.length,
    conduct: {
      subtitle: isAC ? `Objeto da Operação (${caseRow.tipo})` : `Conduta Investigada (${caseRow.tipo})`,
      summary: caseRow.resumo || '',
      relevantMarket: '',
      tags: [caseRow.tipo, caseRow.setor, isAC ? 'Controle de Estruturas' : 'Controle de Condutas'].filter(Boolean)
    },
    initialFiling: {
      title: initialDoc?.title || '',
      authors: caseRow.partes,
      date: initialDoc?.date || caseRow.autuacao || '—',
      sei: initialDoc?.sei || '—',
      arguments: '',
      requests: ''
    },
    cadeConcerns: recordedFacts(caseRow, docs, hasDee),
    relevantDocs,
    steps,
    andamentos
  };
}
