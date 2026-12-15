import { ref, computed } from 'vue';
import { buildCompanyProfile, filterCompanyCases } from '../analytics/company-profile.js';

async function defaultRequest(route, params) {
  const { request } = await import('../database.js');
  return request(route, params);
}

export function useCompanyProfile({
  bundle,
  deeSet,
  activeCompanyName = ref(null),
  isConsultancyInHighlight,
  closeDossier,
  openDossier,
  navigateToBlock,
  activeBaseTab,
  baseSearch,
  baseHighlightFilter,
  modals,
  requestFn = defaultRequest
}) {
  const companyModalOpen = ref(false);
  const companyCaseFilter = ref('all');
  const companyCaseSearch = ref('');
  const companyRecords = ref([]);
  const companyLoading = ref(false);
  const companyLoadError = ref('');

  let companySeq = 0;

  const meetingProcessNumbers = computed(() => new Set(
    (bundle.value?.reunioes?.documentos || [])
      .map(doc => doc.processo)
      .filter(Boolean)
  ));

  const activeCompanyProfile = computed(() => {
    if (!activeCompanyName.value) return null;
    return buildCompanyProfile(activeCompanyName.value, companyRecords.value, {
      deeSet: deeSet.value,
      meetingProcessNumbers: meetingProcessNumbers.value,
      isConsultancyInHighlight
    });
  });

  const filteredCompanyCases = computed(() => {
    if (!activeCompanyProfile.value) return [];
    return filterCompanyCases(activeCompanyProfile.value.cases, {
      statusFilter: companyCaseFilter.value,
      query: companyCaseSearch.value
    });
  });

  async function openCompanyProfile(companyName) {
    if (!companyName) return;
    const seq = ++companySeq;
    closeDossier();
    if (modals?.value) modals.value.fullRequerentes = false;
    companyCaseFilter.value = 'all';
    companyCaseSearch.value = '';
    activeCompanyName.value = companyName;
    companyRecords.value = [];
    companyLoadError.value = '';
    companyLoading.value = true;
    activeBaseTab.value = 'acervo';
    baseSearch.value = '';
    baseHighlightFilter.value = 'all';
    navigateToBlock('bloco-7');

    try {
      const res = await requestFn('company-cases', { company: companyName });
      if (seq !== companySeq || activeCompanyName.value !== companyName) return;
      companyRecords.value = res.rows || [];
    } catch (error) {
      console.warn(`Failed to load company profile ${companyName}:`, error);
      if (seq === companySeq && activeCompanyName.value === companyName) {
        companyRecords.value = [];
        companyLoadError.value = `Não foi possível consultar os processos da empresa (${error.message}).`;
      }
    } finally {
      if (seq === companySeq && activeCompanyName.value === companyName) {
        companyLoading.value = false;
      }
    }
  }

  function openCompanySheet() {
    if (activeCompanyProfile.value) companyModalOpen.value = true;
  }

  function closeCompanySheet() {
    companyModalOpen.value = false;
  }

  function openCaseFromCompany(item) {
    companyModalOpen.value = false;
    openDossier(item);
  }

  function clearCompanyFilter() {
    companySeq += 1;
    activeCompanyName.value = null;
    companyModalOpen.value = false;
    companyRecords.value = [];
    companyLoadError.value = '';
    companyLoading.value = false;
  }

  return {
    activeCompanyName,
    companyModalOpen,
    companyCaseFilter,
    companyCaseSearch,
    companyLoading,
    companyLoadError,
    activeCompanyProfile,
    filteredCompanyCases,
    openCompanyProfile,
    openCompanySheet,
    closeCompanySheet,
    openCaseFromCompany,
    clearCompanyFilter
  };
}
