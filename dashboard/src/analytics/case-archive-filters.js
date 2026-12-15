import { normalize, caseTypeLabel } from './formatters.js';

export function mapCaseRecordToRow(rec, deeSet) {
  const consultoriasList = Array.isArray(rec.consultorias) ? rec.consultorias.filter(Boolean) : [];
  const escritoriosList = Array.isArray(rec.escritorios) ? rec.escritorios.filter(Boolean) : [];
  const partesList = Array.isArray(rec.partes) ? rec.partes.filter(Boolean) : [];
  const setoresList = Array.isArray(rec.setores) ? rec.setores.filter(Boolean) : [];

  const consultancies = consultoriasList.length ? consultoriasList.join('; ') : '-';
  const firms = escritoriosList.length ? escritoriosList.slice(0, 3).join('; ') : '—';
  const parties = partesList.length ? partesList.slice(0, 4).join('; ') : 'Partes não identificadas';

  return {
    processo: rec.processo,
    tipo: caseTypeLabel(rec.classe, rec.rito),
    autuacao: rec.data_autuacao || String(rec.ano || '—'),
    partes: parties,
    partesList,
    escritorio: firms,
    escritoriosList,
    consultoria: consultancies,
    consultoriasList,
    papel: rec.tem_terceiro_interessado == null ? '—' : (rec.tem_terceiro_interessado ? 'Com terceiro' : 'Requerente'),
    setor: setoresList.length ? setoresList[0] : 'Não identificado',
    setoresList,
    status: rec.status || 'Sem prova de encerramento',
    situacao: rec.situacao || '',
    duracao: typeof rec.duracao_dias === 'number' ? `${rec.duracao_dias} dias` : '—',
    duracaoDias: typeof rec.duracao_dias === 'number' ? rec.duracao_dias : null,
    dataDecisao: rec.data_decisao || '',
    prazoLegal: rec.status_prazo || '—',
    tempestividade: rec.no_prazo == null ? '—' : (rec.no_prazo ? 'No prazo' : 'Acima do prazo'),
    complexo: rec.declarado_complexo ? true : null, // never false: an undeclared complexity is unknown
    dee: deeSet.has(rec.processo),
    terceiro: rec.tem_terceiro_interessado == null ? null : Boolean(rec.tem_terceiro_interessado),
    processo_url: rec.processo_url || '',
    n_documentos: rec.indexed_documents ?? rec.n_documentos ?? 0,
    resumo: rec.resumo || ''
  };
}

export function filterWindowRows(windows, { query, highlightFilter, isHighlighted, deeSet }) {
  const qNorm = normalize(query);
  return (windows || [])
    .filter(w => {
      if (highlightFilter === 'only' && !isHighlighted(w.consultancy)) return false;
      if (highlightFilter === 'without' && isHighlighted(w.consultancy)) return false;
      if (qNorm && !normalize(`${w.processo} ${w.consultancy} ${w.label}`).includes(qNorm)) return false;
      return true;
    })
    .map(w => ({
      processo: w.processo,
      tipo: 'Janela',
      autuacao: `Dia ${w.entryDays}`,
      partes: w.label,
      escritorio: '—',
      consultoria: w.consultancy,
      papel: 'Atuação',
      setor: '—',
      status: w.permanenceDays > 30 ? 'Acompanhamento' : 'Ato pontual',
      duracao: `${w.permanenceDays} dias`,
      prazoLegal: `Saída dia ${w.endDay}`,
      tempestividade: 'No prazo',
      complexo: false,
      dee: deeSet.has(w.processo)
    }));
}

export function filterMeetingRows(docs, { query, highlightFilter, firms, isConsultancyInHighlight, deeSet }) {
  const qNorm = normalize(query);
  return (docs || [])
    .filter(doc => {
      const consText = (doc.consultorias || []).join('; ') || '-';
      const firmText = (doc.escritorios || []).join('; ') || '—';
      if (highlightFilter === 'only' && !isConsultancyInHighlight(consText)) return false;
      if (highlightFilter === 'without' && (consText === '-' || isConsultancyInHighlight(consText))) return false;
      if (firms.length && !firms.some(b => normalize(firmText).includes(normalize(b)))) return false;
      if (qNorm && !normalize(`${doc.processo} ${doc.titulo} ${doc.parte_interessada} ${consText} ${firmText} ${doc.sei}`).includes(qNorm)) return false;
      return true;
    })
    .map(doc => ({
      processo: doc.processo,
      tipo: doc.classe ? doc.classe.toUpperCase() : 'CADE',
      autuacao: doc.data || String(doc.ano_evento || '—'),
      partes: `${doc.titulo || 'Reunião'} · ${(doc.participantes || []).slice(0, 3).join(', ') || doc.parte_interessada || '—'}`,
      escritorio: (doc.escritorios || []).join('; ') || '—',
      consultoria: (doc.consultorias || []).join('; ') || '-',
      papel: 'Reunião',
      setor: '—',
      status: doc.status_leitura === 'legivel' ? 'Legível' : 'Revisão',
      duracao: `SEI ${doc.sei || '—'}`,
      prazoLegal: 'Lista SEI',
      tempestividade: 'No prazo',
      complexo: false,
      dee: deeSet.has(doc.processo),
      documento_url: doc.documento_url || '',
      processo_url: doc.fonte_url || ''
    }));
}
