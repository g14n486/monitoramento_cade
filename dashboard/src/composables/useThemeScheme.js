import { ref, shallowRef, watch } from 'vue';
import { DEFAULT_LCA_THEME, resolveTheme, applyThemeToDocument, buildHeatmapCellStyle } from '../lca-theme.js';

import '../../resources/themes/lca-blue/theme.css';
import '../../resources/themes/lca-green/theme.css';

const themePresets = [
  { key: 'lca-blue', label: 'LCA Azul' },
  { key: 'lca-green', label: 'LCA Verde' }
];

function storedPreference(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}

function readTheme(family, mode) {
  const root = document.documentElement;
  root.dataset.family = family;
  root.dataset.appearance = mode;
  const styles = getComputedStyle(root);
  const tokens = {};
  for (const key of Object.keys(DEFAULT_LCA_THEME[mode])) {
    const value = styles.getPropertyValue('--theme-' + key.replaceAll('_', '-')).trim();
    if (value) tokens[key] = key === 'chart_series' ? value.split(/,\s*/) : value;
  }
  return resolveTheme(mode, { [mode]: tokens });
}

export function useThemeScheme() {
  const previous = storedPreference('cade-theme');
  const savedFamily = storedPreference('cade-theme-family');
  const migrated = { lca_azul: 'lca-blue', lca_verde: 'lca-green', 'lca_verde - Copia': 'lca-green' };
  const preferred = migrated[savedFamily] || savedFamily;
  const themeFamily = ref(themePresets.find(preset => preset.key === preferred)?.key
    || (previous === 'lca_green' ? 'lca-green' : 'lca-blue'));
  const themeMode = ref(previous === 'dark' ? 'dark' : 'light');
  const activeTheme = shallowRef();

  watch([themeFamily, themeMode], ([family, mode]) => {
    activeTheme.value = readTheme(family, mode);
    applyThemeToDocument(activeTheme.value);
    try {
      localStorage.setItem('cade-theme', mode);
      localStorage.setItem('cade-theme-family', family);
    } catch { /* Storage can be unavailable in private browsing. */ }
  }, { immediate: true });

  function heatmapCellStyle(val, isPrimary, maxVal) {
    return buildHeatmapCellStyle(val, maxVal, isPrimary, activeTheme.value);
  }

  return { themeMode, themeFamily, themePresets, activeTheme, heatmapCellStyle };
}
