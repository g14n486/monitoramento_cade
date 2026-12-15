import { ref, computed } from 'vue';
import { isNameInList } from '../analytics/formatters.js';

export const FILTER_CATEGORIES = Object.freeze([
  { key: 'destaque', label: 'Destaque / Grupo', icon: 'sparkles', short: 'Destaque' },
  { key: 'tipo', label: 'Tipo', icon: 'layers', short: 'Tipo' },
  { key: 'risco', label: 'Situação / Risco', icon: 'alert-circle', short: 'Risco' },
  { key: 'setor', label: 'Setor CNAE', icon: 'building-2', short: 'Setor' },
  { key: 'escritorio', label: 'Escritório', icon: 'briefcase', short: 'Banca' }
]);

export function useFilterTags() {
  const filterPopoverOpen = ref(false);
  const activeFilterCat = ref('destaque');
  const activeTags = ref([{ category: 'destaque', value: 'LCA' }]);

  const highlightedConsultancies = computed(() =>
    activeTags.value.filter(t => t.category === 'destaque').map(t => t.value)
  );

  const isHighlighted = name => isNameInList(name, highlightedConsultancies.value);

  const isConsultancyInHighlight = rawValue => {
    if (!rawValue || rawValue === '-') return false;
    return String(rawValue)
      .split(';')
      .map(s => s.trim())
      .some(name => isNameInList(name, highlightedConsultancies.value));
  };

  const highlightLabel = computed(() => {
    if (!highlightedConsultancies.value.length) return 'Mercado Total';
    if (highlightedConsultancies.value.length === 1) return highlightedConsultancies.value[0];
    return `Grupo (${highlightedConsultancies.value.length})`;
  });

  // The tags other than the highlight select cases: the summary counts them in the file (route case-totals).
  const selectionFilters = computed(() => {
    const values = category => activeTags.value.filter(t => t.category === category).map(t => t.value);
    return { types: values('tipo'), risks: values('risco'), sectors: values('setor'), firms: values('escritorio') };
  });
  const hasSelection = computed(() => activeTags.value.some(t => t.category !== 'destaque'));

  const hasTag = (category, value) =>
    activeTags.value.some(t => t.category === category && t.value === value);

  function toggleTag(category, value) {
    const idx = activeTags.value.findIndex(t => t.category === category && t.value === value);
    if (idx >= 0) activeTags.value.splice(idx, 1);
    else activeTags.value.push({ category, value });
  }

  function addTagFromChart(category, value) {
    if (!value || hasTag(category, value)) return;
    activeTags.value.push({ category, value });
  }

  function removeTag(category, value) {
    activeTags.value = activeTags.value.filter(t => !(t.category === category && t.value === value));
  }

  function setHighlightGroup(names) {
    activeTags.value = activeTags.value.filter(t => t.category !== 'destaque');
    for (const name of names) activeTags.value.push({ category: 'destaque', value: name });
  }

  function resetTagsToDefault() {
    activeTags.value = [{ category: 'destaque', value: 'LCA' }];
  }

  const hasNonDefaultTags = computed(() => {
    if (activeTags.value.length !== 1) return true;
    return !(activeTags.value[0].category === 'destaque' && activeTags.value[0].value === 'LCA');
  });

  const categoryIcon = cat => FILTER_CATEGORIES.find(c => c.key === cat)?.icon || 'filter';
  const categoryShortLabel = cat => FILTER_CATEGORIES.find(c => c.key === cat)?.short || cat;

  return {
    filterPopoverOpen,
    activeFilterCat,
    filterCategories: FILTER_CATEGORIES,
    activeTags,
    highlightedConsultancies,
    isHighlighted,
    isConsultancyInHighlight,
    highlightLabel,
    selectionFilters,
    hasSelection,
    hasTag,
    toggleTag,
    addTagFromChart,
    removeTag,
    setHighlightGroup,
    resetTagsToDefault,
    hasNonDefaultTags,
    categoryIcon,
    categoryShortLabel
  };
}
