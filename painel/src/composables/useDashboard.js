import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue';
import { BASE_DOWNLOAD_URL, request } from '../database.js';
import { useThemeScheme } from './useThemeScheme.js';
import { useFilterTags } from './useFilterTags.js';
import { useCaseArchive } from './useCaseArchive.js';
import { useCaseDossier } from './useCaseDossier.js';
import { useCompanyProfile } from './useCompanyProfile.js';
import {
  normalize,
  shortConsultancyName,
  isNameInList,
  buildSparklinePoints,
  toCsvContent,
  describeCaseTypes
} from '../analytics/formatters.js';
import { periodLabel } from '../analytics/periods.js';
import {
  computeTimingAnalysis,
  summarizeConsultancies,
  computeHighlightSummary,
  buildMonthlySeries,
  buildAnnualFlowSeries,
  buildCompositionByStage,
  buildShareEvolution
} from '../analytics/market-analytics.js';
import {
  buildPartnershipMatrix,
  buildFirmEvolution,
  buildCnaeOverview,
  buildNaturezaSeries,
  buildRequerentesMatrix
} from '../analytics/network-analytics.js';
import {
  buildDurationAnalytics,
  buildMeetingsAnalytics
} from '../analytics/process-analytics.js';
import {
  buildCaseFlowChart,
  buildCaseStagesChart,
  buildMarketShareChart,
  buildConsultancyActivityChart,
  buildEngagementTimelineChart,
  buildFirmPortfolioChart,
  buildSectorActivityChart,
  buildTransactionTypesChart,
  buildReviewDurationChart,
  buildDurationFactorsChart,
  buildSectorDurationChart,
  buildComplexCasesChart,
  buildMonthlyMeetingsChart,
  buildMeetingParticipantsChart
} from '../chart-builders.js';

export const NAV_BLOCKS = Object.freeze([
  { id: 'bloco-1', label: 'Visão Geral', icon: 'layout-dashboard' },
  { id: 'bloco-2', label: 'Concorrência e Ciclo', icon: 'trending-up' },
  { id: 'bloco-3', label: 'Escritórios e Parcerias', icon: 'briefcase' },
  { id: 'bloco-4', label: 'Setores e Requerentes', icon: 'layers' },
  { id: 'bloco-5', label: 'Prazos e Complexidade', icon: 'clock' },
  { id: 'bloco-6', label: 'Reuniões no CADE', icon: 'users' },
  { id: 'bloco-7', label: 'Base Processual', icon: 'database' }
]);

const DEFAULT_FIRM_MIN_PORTFOLIO = 10;

export function useDashboard() {
  const {
    themeMode,
    themePresets,
    activeTheme,
    themeFamily,
    heatmapCellStyle: baseHeatmapStyle
  } = useThemeScheme();
  const filterState = useFilterTags();

  const bundle = ref(null);
  const loading = ref(true);
  const loadError = ref('');

  async function loadDashboard() {
    loading.value = true;
    loadError.value = '';
    try {
      bundle.value = await request('dashboard');
    } catch (err) {
      loadError.value = err?.message || 'Não foi possível carregar a base analítica.';
    } finally {
      loading.value = false;
    }
  }
  loadDashboard();

  // Layout & UI state
  const sidebarCollapsed = ref(false);
  const mobileMenuOpen = ref(false);
  const viewMode = ref('continuous');
  const activeBlock = ref('bloco-1');
  const collapsedSections = ref({});

  const caseFlowMode = ref('mensal');
  const competitionTab = ref('share');
  const engagementTimelineMode = ref('range');
  const firmPortfolioMode = ref('quadrant');
  const matrixMode = ref('same_side');
  const durationTab = ref('prazos');
  const meetingParticipantsMode = ref('consultorias');
  const accordions = ref({ consultancyActivity: false, engagementTimeline: false, partnershipMatrix: false, reviewDuration: false });
  const modals = ref({ fullMatrix: false, fullRequerentes: false });
  const modalMatrixSearch = ref('');
  const firmMinCutoff = ref(DEFAULT_FIRM_MIN_PORTFOLIO);

  const chartRefs = {
    caseFlow: ref(null), caseStages: ref(null), marketShare: ref(null), consultancyActivity: ref(null),
    engagementTimeline: ref(null), firmPortfolio: ref(null), sectorActivity: ref(null), transactionTypes: ref(null),
    reviewDuration: ref(null), durationFactors: ref(null), sectorDuration: ref(null), complexCases: ref(null),
    monthlyMeetings: ref(null), meetingParticipants: ref(null)
  };

  // ==================== DERIVED ANALYTICS ====================
  const casosList = computed(() => Object.values(bundle.value?.casos || {}));
  const deeSet = computed(() => new Set(bundle.value?.dee?.processos || []));
  const timing = computed(() => computeTimingAnalysis(casosList.value));
  const consultancySummary = computed(() => summarizeConsultancies(bundle.value, timing.value));
  const consultanciesData = computed(() => consultancySummary.value.rows);

  const summaryDate = computed(() => {
    const raw = bundle.value?.base?.data_extracao;
    return raw ? raw.split('-').reverse().join('/') : '—';
  });

  const dossierState = useCaseDossier({ bundle, deeSet });
  const sharedCompanyName = ref(null);

  const archiveState = useCaseArchive({
    bundle,
    timing,
    deeSet,
    activeTags: filterState.activeTags,
    activeCompanyName: sharedCompanyName,
    highlightedConsultancies: filterState.highlightedConsultancies,
    isHighlighted: filterState.isHighlighted,
    isConsultancyInHighlight: filterState.isConsultancyInHighlight
  });

  const companyState = useCompanyProfile({
    bundle,
    deeSet,
    activeCompanyName: sharedCompanyName,
    isConsultancyInHighlight: filterState.isConsultancyInHighlight,
    closeDossier: dossierState.closeDossier,
    openDossier: dossierState.openDossier,
    navigateToBlock,
    activeBaseTab: archiveState.activeBaseTab,
    baseSearch: archiveState.baseSearch,
    baseHighlightFilter: archiveState.baseHighlightFilter,
    modals
  });

  // Totals of the selection made by the tags: counted in the file; null while no tag selects or the count is on its way.
  const selectionTotals = ref(null);
  let totalsSeq = 0;
  watch([bundle, filterState.selectionFilters, filterState.highlightedConsultancies], async () => {
    const seq = ++totalsSeq;
    if (!bundle.value || !filterState.hasSelection.value) {
      selectionTotals.value = null;
      return;
    }
    try {
      const totals = await request('case-totals', {
        filters: filterState.selectionFilters.value,
        highlight: filterState.highlightedConsultancies.value
      });
      if (seq === totalsSeq) selectionTotals.value = totals;
    } catch (error) {
      console.warn('Error counting the selection:', error);
      if (seq === totalsSeq) selectionTotals.value = null;
    }
  }, { deep: true });

  const kpiMetrics = computed(() => {
    const selection = selectionTotals.value;
    const totalCases = selection ? selection.cases : (bundle.value?.base?.processos || 0);
    const totalRecords = selection ? selection.documents : (bundle.value?.base?.linhas || 0);
    return {
      isSelection: Boolean(selection),
      totalCases,
      totalRecords,
      casesWithOpinions: selection ? selection.withOpinion : (consultancySummary.value.totalWithOpinion || 0),
      recordsPerCase: totalCases ? (totalRecords / totalCases).toFixed(1).replace('.', ',') : '0,0'
    };
  });

  const highlightSummary = computed(() => {
    const summary = computeHighlightSummary(casosList.value, filterState.highlightedConsultancies.value, consultancySummary.value.totalWithOpinion);
    const selection = selectionTotals.value;
    if (!selection) return summary;
    const share = selection.withOpinion ? ((selection.highlighted / selection.withOpinion) * 100).toFixed(1) : '0.0';
    return { ...summary, selectedCases: selection.highlighted, share };
  });

  const highlightTiming = computed(() => {
    const target = filterState.highlightedConsultancies.value.length ? filterState.highlightedConsultancies.value : ['LCA'];
    const matching = timing.value.windows.filter(w => isNameInList(w.consultancy, target));
    if (!matching.length) return { entry: 0, perm: 0 };
    const entries = matching.map(w => w.entryDays).sort((a, b) => a - b);
    const perms = matching.map(w => w.permanenceDays).sort((a, b) => a - b);
    const mid = Math.floor(entries.length / 2);
    return { entry: entries[mid], perm: perms[mid] };
  });

  const monthlySeries = computed(() =>
    buildMonthlySeries(bundle.value?.meses, casosList.value, filterState.highlightedConsultancies.value)
  );
  const annualFlow = computed(() =>
    buildAnnualFlowSeries(
      bundle.value?.universo,
      bundle.value?.atuacao_filtros?.todos__todos?.anual,
      filterState.highlightedConsultancies.value,
      bundle.value?.base?.data_extracao
    )
  );
  const compositionByStage = computed(() => buildCompositionByStage(bundle.value?.situacao_classe));
  const shareEvolution = computed(() =>
    buildShareEvolution(
      bundle.value?.atuacao_filtros?.todos__todos?.anual,
      consultanciesData.value,
      filterState.highlightedConsultancies.value
    )
  );

  const partnershipMatrix = computed(() =>
    buildPartnershipMatrix(
      bundle.value?.matriz_bancas_filtros?.todos__todos__todos,
      bundle.value?.bancas_filtros?.todos__todos__todos,
      matrixMode.value,
      filterState.highlightedConsultancies.value
    )
  );
  const firmEvolution = computed(() => buildFirmEvolution(bundle.value?.escritorios_serie));

  // The cut-off never starts above the largest portfolio, or the firm table would open empty.
  watch(() => partnershipMatrix.value.maxPortfolio, largestPortfolio => {
    if (firmMinCutoff.value > largestPortfolio) firmMinCutoff.value = largestPortfolio;
  });

  const modalMatrixRows = computed(() => {
    const q = normalize(modalMatrixSearch.value);
    return partnershipMatrix.value.allRows.filter(r => !q || normalize(r.firm).includes(q));
  });

  const filteredFirmsTable = computed(() =>
    partnershipMatrix.value.allRows.filter(f => f.portfolio >= Number(firmMinCutoff.value || 1))
  );

  const cnaeData = computed(() =>
    buildCnaeOverview(
      bundle.value?.cnae,
      bundle.value?.cnae_serie,
      casosList.value,
      filterState.highlightedConsultancies.value
    )
  );

  const naturezaSeries = computed(() => buildNaturezaSeries(bundle.value?.natureza));
  const requerentesMatrix = computed(() =>
    buildRequerentesMatrix(
      bundle.value?.matriz_req_esc,
      bundle.value?.top_requerentes,
      casosList.value,
      filterState.highlightedConsultancies.value
    )
  );

  const durationAnalytics = computed(() =>
    buildDurationAnalytics(
      bundle.value?.prazos_analise,
      bundle.value?.complexos,
      bundle.value?.dee,
      casosList.value,
      filterState.highlightedConsultancies.value
    )
  );

  const meetingsAnalytics = computed(() =>
    buildMeetingsAnalytics(bundle.value?.reunioes, filterState.highlightedConsultancies.value)
  );

  // How many published cases fill each field (bundle.cobertura). Without it (an older file) everything is shown.
  const coverage = computed(() => bundle.value?.cobertura || null);
  const casesOfOtherClasses = computed(() =>
    Object.values(bundle.value?.universo || {}).reduce((sum, year) => sum + (year.outros || 0), 0)
  );
  const periods = computed(() => ({
    caseTypes: describeCaseTypes(coverage.value?.types, casesOfOtherClasses.value),
    monthly: monthlySeries.value.period,
    share: periodLabel(shareEvolution.value.years),
    sectorTrend: periodLabel(cnaeData.value[0]?.trendYears || [])
  }));
  const isCovered = field => {
    const counts = coverage.value?.fields;
    return !counts || !(field in counts) || counts[field] > 0;
  };
  const withCases = (options, counts) => (counts ? options.filter(option => (counts[option] ?? 1) > 0) : options);

  const categoryOptionsMap = computed(() => ({
    destaque: consultanciesData.value.slice(0, 14).map(c => c.name),
    tipo: withCases(['AC Sumário', 'AC Ordinário', 'IA', 'PA'], coverage.value?.types),
    risco: withCases(['Declarado Complexo', 'Com Parecer Econômico', 'Atuação do DEE', 'Com Terceiro Interessado'], coverage.value?.risks),
    setor: cnaeData.value.map(c => c.name),
    escritorio: partnershipMatrix.value.topRows.slice(0, 14).map(f => f.firm)
  }));

  const currentCategoryOptions = computed(() => categoryOptionsMap.value[filterState.activeFilterCat.value] || []);

  // ==================== ECHARTS OPTIONS ====================
  const hasHighlight = computed(() => filterState.highlightedConsultancies.value.length > 0);
  const hlLabel = filterState.highlightLabel;

  const caseFlowOptions = computed(() => buildCaseFlowChart({
    mode: caseFlowMode.value,
    monthly: monthlySeries.value,
    annual: annualFlow.value,
    highlightLabel: hlLabel.value,
    hasHighlight: hasHighlight.value
  }, activeTheme.value));

  const caseStagesOptions = computed(() => buildCaseStagesChart({ composition: compositionByStage.value }, activeTheme.value));

  const marketShareOptions = computed(() => buildMarketShareChart({
    years: shareEvolution.value.years,
    series: shareEvolution.value.series,
    isHighlighted: filterState.isHighlighted
  }, activeTheme.value));

  const consultancyActivityOptions = computed(() => buildConsultancyActivityChart({
    consultancies: consultanciesData.value,
    isHighlighted: filterState.isHighlighted
  }, activeTheme.value));

  const engagementTimelineOptions = computed(() => buildEngagementTimelineChart({
    mode: engagementTimelineMode.value,
    consultancies: consultanciesData.value,
    ganttCases: timing.value.ganttCases,
    overallEntryMedian: timing.value.entryMedian,
    isHighlighted: filterState.isHighlighted
  }, activeTheme.value));

  const firmPortfolioOptions = computed(() => buildFirmPortfolioChart({
    mode: firmPortfolioMode.value,
    firms: partnershipMatrix.value.allRows,
    firmEvolution: firmEvolution.value,
    hasHighlight: hasHighlight.value
  }, activeTheme.value));

  const sectorActivityOptions = computed(() => buildSectorActivityChart({
    sectors: cnaeData.value,
    highlightLabel: hlLabel.value,
    hasHighlight: hasHighlight.value
  }, activeTheme.value));

  const transactionTypesOptions = computed(() => buildTransactionTypesChart(naturezaSeries.value, activeTheme.value));

  const reviewDurationOptions = computed(() => buildReviewDurationChart({
    boxplotRows: durationAnalytics.value.boxplotRows,
    highlightLabel: hlLabel.value,
    hasHighlight: hasHighlight.value
  }, activeTheme.value));

  const durationFactorsOptions = computed(() => buildDurationFactorsChart({ factors: durationAnalytics.value.factors }, activeTheme.value));

  const sectorDurationOptions = computed(() => buildSectorDurationChart({
    sectors: durationAnalytics.value.slowSectors,
    hasHighlight: hasHighlight.value
  }, activeTheme.value));

  const complexCasesOptions = computed(() => buildComplexCasesChart(durationAnalytics.value.yearlyComplexDee, activeTheme.value));

  const monthlyMeetingsOptions = computed(() => buildMonthlyMeetingsChart({
    ...meetingsAnalytics.value.monthly,
    highlightLabel: hlLabel.value
  }, activeTheme.value));

  const meetingParticipantsOptions = computed(() => buildMeetingParticipantsChart({
    items: meetingParticipantsMode.value === 'consultorias'
      ? meetingsAnalytics.value.topConsultancies
      : meetingsAnalytics.value.topFirms,
    isHighlighted: filterState.isHighlighted
  }, activeTheme.value));

  const formatNum = n => new Intl.NumberFormat('pt-BR').format(Number(n || 0));

  const baseTabs = computed(() => [
    { key: 'acervo', label: 'Acervo Geral', count: formatNum(bundle.value?.casesTotal || 0) },
    { key: 'economica', label: 'Atuação Econômica', count: formatNum(casosList.value.length) },
    { key: 'complexos', label: 'Complexos', count: formatNum(durationAnalytics.value.complexTotal) },
    { key: 'dee', label: 'DEE', count: formatNum(durationAnalytics.value.dee.processos || 0) },
    { key: 'terceiros', label: 'Terceiros', count: formatNum(bundle.value?.prazos_analise?.indicadores?.todos_ac_terceiro?.n_total || 0) },
    { key: 'janelas', label: 'Janelas', count: formatNum(timing.value.totalPairs) },
    { key: 'reunioes', label: 'Reuniões', count: formatNum(meetingsAnalytics.value.indicadores.documentos || 0) },
    { key: 'favoritos', label: 'Favoritos', count: formatNum(archiveState.favorites.value.length) }
  ]);

  const hasNonDefaultTags = computed(() =>
    filterState.hasNonDefaultTags.value || Boolean(companyState.activeCompanyName.value)
  );

  function resetFilters() {
    filterState.resetTagsToDefault();
    companyState.clearCompanyFilter();
    archiveState.baseSearch.value = '';
    archiveState.baseHighlightFilter.value = 'all';
  }

  function handleKeyDown(event) {
    if (event.key !== 'Escape') return;
    if (dossierState.activeDossier.value) {
      if (dossierState.activePartyPopover.value) dossierState.activePartyPopover.value = null;
      else if (dossierState.dossierFullscreen.value) dossierState.dossierFullscreen.value = false;
      else dossierState.closeDossier();
    } else if (companyState.companyModalOpen.value) {
      companyState.closeCompanySheet();
    } else if (companyState.activeCompanyName.value) {
      companyState.clearCompanyFilter();
    }
  }

  onMounted(() => window.addEventListener('keydown', handleKeyDown));
  onBeforeUnmount(() => window.removeEventListener('keydown', handleKeyDown));

  const isBlockVisible = id => viewMode.value === 'continuous' || activeBlock.value === id;
  const toggleSection = id => { collapsedSections.value[id] = !collapsedSections.value[id]; };

  function navigateToBlock(id) {
    activeBlock.value = id;
    collapsedSections.value[id] = false;
    if (viewMode.value === 'continuous') {
      nextTick(() => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
    }
  }

  function drillDownToBase(tabKey) {
    archiveState.activeBaseTab.value = tabKey;
    navigateToBlock('bloco-7');
  }

  function heatmapCellStyle(val, isPrimary, maxVal = partnershipMatrix.value.maxCell) {
    return baseHeatmapStyle(val, isPrimary, maxVal);
  }

  function exportChart(refKey, filename) {
    chartRefs[refKey]?.value?.exportPng(filename);
  }

  function downloadCSV(filename, rows, cols) {
    const csv = toCsvContent(rows, cols);
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return {
    themeMode, themePresets, activeTheme, themeFamily, printReport: () => window.print(),
    loading, loadError, loadDashboard, summaryDate, baseDownloadUrl: BASE_DOWNLOAD_URL,
    settingsOpen: ref(false), sidebarCollapsed, mobileMenuOpen, viewMode, activeBlock, collapsedSections,
    navBlocks: NAV_BLOCKS,
    ...filterState,
    hasNonDefaultTags,
    currentCategoryOptions, resetFilters,
    shortConsultancy: shortConsultancyName,
    kpiMetrics, highlightSummary, highlightTiming, timing, monthlySeries, periods,
    consultanciesData, partnershipMatrix, modalMatrixRows, filteredFirmsTable,
    cnaeData, requerentesMatrix, durationAnalytics, meetingsAnalytics, isCovered,
    caseFlowMode, competitionTab, engagementTimelineMode, firmPortfolioMode, matrixMode, durationTab, meetingParticipantsMode,
    accordions, modals, modalMatrixSearch, firmMinCutoff,
    caseFlowOptions, caseStagesOptions, marketShareOptions, consultancyActivityOptions, engagementTimelineOptions, firmPortfolioOptions, sectorActivityOptions, transactionTypesOptions,
    reviewDurationOptions, durationFactorsOptions, sectorDurationOptions, complexCasesOptions, monthlyMeetingsOptions, meetingParticipantsOptions,
    ...chartRefs,
    baseTabs,
    ...archiveState,
    ...dossierState,
    ...companyState,
    isBlockVisible, toggleSection, navigateToBlock, drillDownToBase,
    formatNum, heatmapCellStyle,
    sparklinePoints: buildSparklinePoints, exportChart, downloadCSV
  };
}
