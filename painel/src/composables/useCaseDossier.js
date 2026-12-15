import { ref, computed } from 'vue';
import { mapCaseRecordToRow } from '../analytics/case-archive-filters.js';
import { normalize } from '../analytics/formatters.js';
import {
  parseCaseParties,
  findRelatedActiveCases,
  buildCaseTimeline
} from '../analytics/case-timeline.js';

async function defaultRequest(route, params) {
  const { request } = await import('../database.js');
  return request(route, params);
}

export function useCaseDossier({ bundle, deeSet, requestFn = defaultRequest }) {
  const activeDossier = ref(null);
  const activeRawCase = ref(null);
  const dossierFullscreen = ref(false);
  const dossierHistory = ref([]);
  const activePartyPopover = ref(null);
  const dossierDocs = ref([]);
  const dossierLoading = ref(false);
  const relatedCandidates = ref([]);

  const dossierTrackingTab = ref('estagios');
  const dossierAndamentoSearch = ref('');
  const dossierUnitFilter = ref('ALL');
  const dossierDocCategoryFilter = ref('ALL');

  let dossierSeq = 0;

  const activeDossierUrl = computed(() => {
    const row = activeDossier.value;
    if (!row) return '';
    if (row.processo_url) return row.processo_url;
    return `https://sei.cade.gov.br/sei/modulos/pesquisa/md_pesq_processo_exibir.php?p=${encodeURIComponent(row.processo)}`;
  });

  const parsedParties = computed(() => parseCaseParties(activeDossier.value));

  const dossierTracking = computed(() => buildCaseTimeline({
    caseRow: activeDossier.value,
    rawCase: activeRawCase.value,
    documents: dossierDocs.value,
    meetingDocuments: bundle.value?.reunioes?.documentos || [],
    deeSet: deeSet.value
  }));

  const relatedActiveCases = computed(() => findRelatedActiveCases(
    activeDossier.value?.processo,
    parsedParties.value,
    relatedCandidates.value,
    deeSet.value
  ));

  function getPartyActiveCases(partyName) {
    const target = normalize(partyName);
    if (!target) return [];
    return relatedActiveCases.value
      .filter(item => item.matchedParties.some(m => normalize(m.name) === target))
      .map(item => item.row);
  }

  function partyActiveCaseCount(partyName) {
    return getPartyActiveCases(partyName).length;
  }

  function handlePartyActiveClick(partyName) {
    const matches = getPartyActiveCases(partyName);
    if (!matches.length) return;
    if (matches.length === 1) {
      activePartyPopover.value = null;
      openRelatedCase(matches[0]);
      return;
    }
    activePartyPopover.value = activePartyPopover.value === partyName ? null : partyName;
  }

  const dossierAvailableUnits = computed(() => {
    const units = new Set();
    for (const ev of dossierTracking.value?.andamentos || []) {
      if (ev.unit) units.add(ev.unit);
    }
    return Array.from(units);
  });

  const filteredAndamentos = computed(() => {
    const list = dossierTracking.value?.andamentos || [];
    const qNorm = normalize(dossierAndamentoSearch.value.trim());
    const unit = dossierUnitFilter.value;
    return list.filter(ev => {
      if (unit !== 'ALL' && ev.unit !== unit) return false;
      if (qNorm && !normalize(`${ev.date} ${ev.unit} ${ev.desc}`).includes(qNorm)) return false;
      return true;
    });
  });

  const displayedAndamentos = computed(() =>
    dossierFullscreen.value ? filteredAndamentos.value : filteredAndamentos.value.slice(0, 12)
  );

  const dossierDocCategories = computed(() => {
    const categories = new Set();
    for (const doc of dossierTracking.value?.relevantDocs || []) {
      if (doc.category) categories.add(doc.category);
    }
    return Array.from(categories);
  });

  const filteredRelevantDocs = computed(() => {
    const list = dossierTracking.value?.relevantDocs || [];
    if (dossierDocCategoryFilter.value === 'ALL') return list;
    return list.filter(doc => doc.category === dossierDocCategoryFilter.value);
  });

  function resetTimelineControls() {
    dossierTrackingTab.value = 'estagios';
    dossierAndamentoSearch.value = '';
    dossierUnitFilter.value = 'ALL';
    dossierDocCategoryFilter.value = 'ALL';
    activePartyPopover.value = null;
  }

  async function loadDossierContext(row) {
    const seq = ++dossierSeq;
    dossierDocs.value = [];
    relatedCandidates.value = [];
    activeRawCase.value = null;
    dossierLoading.value = true;

    try {
      const detail = await requestFn('dossier', { number: row.processo });
      if (seq !== dossierSeq || activeDossier.value?.processo !== row.processo) return;
      activeRawCase.value = detail.case || null;
      if (detail.case) {
        activeDossier.value = { ...mapCaseRecordToRow(detail.case, deeSet.value), ...row, partesList: detail.case.partes || row.partesList };
      }
      dossierDocs.value = (detail.documents || []).slice(0, 80);

      const partyNames = Array.from(new Set(
        [...(parsedParties.value.left || []), ...(parsedParties.value.right || [])]
          .map(entry => entry.name)
          .filter(Boolean)
      ));
      if (partyNames.length) {
        const related = await requestFn('related-cases', { number: row.processo, parties: partyNames });
        if (seq !== dossierSeq || activeDossier.value?.processo !== row.processo) return;
        relatedCandidates.value = related.rows || [];
      }
    } catch (error) {
      console.warn(`Failed to load dossier ${row.processo}:`, error);
      if (seq === dossierSeq && activeDossier.value?.processo === row.processo) {
        dossierDocs.value = [];
        relatedCandidates.value = [];
      }
    } finally {
      if (seq === dossierSeq && activeDossier.value?.processo === row.processo) {
        dossierLoading.value = false;
      }
    }
  }

  async function openDossier(row) {
    if (!row) return;
    dossierHistory.value = [];
    activeDossier.value = row;
    resetTimelineControls();
    await loadDossierContext(row);
  }

  async function openRelatedCase(row) {
    if (!row) return;
    if (activeDossier.value) dossierHistory.value.push(activeDossier.value);
    activeDossier.value = row;
    resetTimelineControls();
    await loadDossierContext(row);
  }

  async function goBackDossier() {
    if (!dossierHistory.value.length) return;
    const previous = dossierHistory.value.pop();
    activeDossier.value = previous;
    resetTimelineControls();
    await loadDossierContext(previous);
  }

  function toggleDossierFullscreen() {
    dossierFullscreen.value = !dossierFullscreen.value;
  }

  function closeDossier() {
    dossierSeq += 1;
    activeDossier.value = null;
    activeRawCase.value = null;
    dossierFullscreen.value = false;
    dossierHistory.value = [];
    activePartyPopover.value = null;
    dossierDocs.value = [];
    relatedCandidates.value = [];
    dossierLoading.value = false;
  }

  return {
    activeDossier,
    activeDossierUrl,
    dossierFullscreen,
    dossierHistory,
    activePartyPopover,
    dossierDocs,
    dossierLoading,
    dossierTrackingTab,
    dossierAndamentoSearch,
    dossierUnitFilter,
    dossierDocCategoryFilter,
    dossierTracking,
    parsedParties,
    relatedActiveCases,
    partyActiveCaseCount,
    getPartyActiveCases,
    handlePartyActiveClick,
    dossierAvailableUnits,
    filteredAndamentos,
    displayedAndamentos,
    dossierDocCategories,
    filteredRelevantDocs,
    openDossier,
    openRelatedCase,
    goBackDossier,
    toggleDossierFullscreen,
    closeDossier
  };
}
