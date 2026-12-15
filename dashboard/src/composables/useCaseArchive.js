import { ref, watch } from 'vue';
import { normalize } from '../analytics/formatters.js';
import {
  mapCaseRecordToRow,
  filterWindowRows,
  filterMeetingRows
} from '../analytics/case-archive-filters.js';

export const BASE_PAGE_SIZE = 20;

async function defaultRequest(route, params) {
  const { request } = await import('../database.js');
  return request(route, params);
}

function readStoredFavorites() {
  try {
    const raw = localStorage.getItem('cade-favorites');
    if (raw) return JSON.parse(raw);
  } catch { /* Storage may be disabled */ }
  return [];
}

export function useCaseArchive({
  bundle,
  timing,
  deeSet,
  activeTags,
  activeCompanyName,
  highlightedConsultancies,
  isHighlighted,
  isConsultancyInHighlight,
  requestFn = defaultRequest
}) {
  const activeBaseTab = ref('acervo');
  const baseSearch = ref('');
  const baseHighlightFilter = ref('all');
  const econViewMode = ref('table');
  const basePage = ref(0);
  const baseResult = ref({ total: 0, rows: [] });
  const baseLoading = ref(false);
  const favorites = ref(readStoredFavorites());

  let baseQuerySeq = 0;

  function slicePage(rows) {
    const start = basePage.value * BASE_PAGE_SIZE;
    return { total: rows.length, rows: rows.slice(start, start + BASE_PAGE_SIZE) };
  }

  async function refreshBaseRows() {
    if (!bundle.value) return;
    const seq = ++baseQuerySeq;
    const query = baseSearch.value.trim();
    const tab = activeBaseTab.value;
    const company = activeCompanyName?.value || '';
    const companyNorm = normalize(company);

    if (tab === 'janelas') {
      const rows = filterWindowRows(timing.value.windows, {
        query,
        highlightFilter: baseHighlightFilter.value,
        isHighlighted,
        deeSet: deeSet.value
      });
      baseResult.value = slicePage(
        companyNorm ? rows.filter(r => normalize(r.partes).includes(companyNorm)) : rows
      );
      return;
    }

    const firms = activeTags.value.filter(t => t.category === 'escritorio').map(t => t.value);
    if (tab === 'reunioes') {
      const rows = filterMeetingRows(bundle.value?.reunioes?.documentos, {
        query,
        highlightFilter: baseHighlightFilter.value,
        firms,
        isConsultancyInHighlight,
        deeSet: deeSet.value
      });
      baseResult.value = slicePage(
        companyNorm ? rows.filter(r => normalize(r.partes).includes(companyNorm)) : rows
      );
      return;
    }

    baseLoading.value = true;
    try {
      const processNumbers = tab === 'favoritos' ? [...favorites.value] : undefined;

      const res = await requestFn('cases', {
        q: query,
        offset: basePage.value * BASE_PAGE_SIZE,
        limit: BASE_PAGE_SIZE,
        filters: {
          types: activeTags.value.filter(t => t.category === 'tipo').map(t => t.value),
          risks: activeTags.value.filter(t => t.category === 'risco').map(t => t.value),
          sectors: activeTags.value.filter(t => t.category === 'setor').map(t => t.value),
          firms,
          company,
          highlightConsultancies: highlightedConsultancies.value,
          highlightMode: baseHighlightFilter.value,
          onlyDee: tab === 'dee',
          onlyEconomic: tab === 'economica',
          onlyComplex: tab === 'complexos',
          onlyThirdParty: tab === 'terceiros',
          processNumbers
        }
      });
      if (seq !== baseQuerySeq) return;
      baseResult.value = {
        total: res.total,
        rows: res.rows.map(rec => mapCaseRecordToRow(rec, deeSet.value))
      };
    } catch (error) {
      console.warn('Error querying cases archive:', error);
      if (seq === baseQuerySeq) baseResult.value = { total: 0, rows: [] };
    } finally {
      if (seq === baseQuerySeq) baseLoading.value = false;
    }
  }

  watch([bundle, activeBaseTab, baseSearch, baseHighlightFilter, activeTags, activeCompanyName], () => {
    basePage.value = 0;
    refreshBaseRows();
  }, { deep: true });

  watch(favorites, () => {
    if (activeBaseTab.value === 'favoritos') {
      basePage.value = 0;
      refreshBaseRows();
    }
  }, { deep: true });

  watch(basePage, () => refreshBaseRows());

  function toggleFavorite(proc) {
    const idx = favorites.value.indexOf(proc);
    if (idx >= 0) favorites.value.splice(idx, 1);
    else favorites.value.push(proc);
    try { localStorage.setItem('cade-favorites', JSON.stringify(favorites.value)); } catch { /* ignore */ }
  }

  return {
    activeBaseTab,
    baseSearch,
    baseHighlightFilter,
    econViewMode,
    basePage,
    basePageSize: BASE_PAGE_SIZE,
    baseResult,
    baseLoading,
    favorites,
    toggleFavorite
  };
}
