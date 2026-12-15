export const LCA_THMX_PALETTE = Object.freeze({
  dk1: '#000000',
  lt1: '#FFFFFF',
  dk2: '#BF9000',
  lt2: '#56612B',
  accent1: '#B02817',
  accent2: '#98A400',
  accent3: '#DCFA00',
  accent4: '#325A87',
  accent5: '#793722',
  accent6: '#B89A3B',
  hlink: '#325A87',
  folHlink: '#DCFA00'
});

export const THEME_PRESETS = Object.freeze([
  { key: 'light', label: 'LCA Azul' },
  { key: 'lca_green', label: 'LCA Verde' },
  { key: 'dark', label: 'Escuro' }
]);

export const DEFAULT_LCA_THEME = Object.freeze({
  palette: LCA_THMX_PALETTE,
  typography: {
    font_sans: "Poppins, 'Segoe UI', system-ui, -apple-system, sans-serif"
  },
  light: {
    brand: '#325A87',
    alert: '#BF9000',
    positive: '#56612B',
    danger: '#B02817',
    secondary: '#793722',
    accent_warm: '#B89A3B',
    accent_lime: '#98A400',
    canvas: '#F6F7F5',
    surface: '#FFFFFF',
    surface_muted: '#F1F3F0',
    surface_hover: '#ECEFE9',
    border: '#DDE2DC',
    border_subtle: '#EBEEE9',
    ink: '#1C2127',
    ink_muted: '#56606B',
    ink_subtle: '#848F99',
    chart_neutral_1: '#D5DBD6',
    chart_neutral_2: '#9BA5AE',
    chart_neutral_3: '#596570',
    chart_grid: '#EEF1ED',
    chart_axis: '#66717C',
    chart_series: ['#325A87', '#BF9000', '#56612B', '#B02817', '#793722', '#B89A3B', '#98A400']
  },
  lca_green: {
    brand: '#56612B',
    alert: '#BF9000',
    positive: '#6E7A1E',
    danger: '#B02817',
    secondary: '#325A87',
    accent_warm: '#B89A3B',
    accent_lime: '#98A400',
    canvas: '#F5F6F1',
    surface: '#FFFFFF',
    surface_muted: '#EEF1E6',
    surface_hover: '#E6EADB',
    border: '#D7DDD0',
    border_subtle: '#E7ECE0',
    ink: '#1D2318',
    ink_muted: '#535D4B',
    ink_subtle: '#7D8775',
    chart_neutral_1: '#D4DACB',
    chart_neutral_2: '#97A28E',
    chart_neutral_3: '#596452',
    chart_grid: '#ECEFE6',
    chart_axis: '#616B59',
    chart_series: ['#56612B', '#98A400', '#BF9000', '#325A87', '#B02817', '#793722', '#B89A3B']
  },
  dark: {
    brand: '#79A7D6',
    alert: '#E0B544',
    positive: '#9CB26B',
    danger: '#E06D5E',
    secondary: '#C98972',
    accent_warm: '#D6BC6A',
    accent_lime: '#B8C645',
    canvas: '#12161B',
    surface: '#1A2128',
    surface_muted: '#212A33',
    surface_hover: '#29343F',
    border: '#313D49',
    border_subtle: '#252F39',
    ink: '#E8EDF2',
    ink_muted: '#A8B3BE',
    ink_subtle: '#798694',
    chart_neutral_1: '#3A4652',
    chart_neutral_2: '#647484',
    chart_neutral_3: '#8FA0B0',
    chart_grid: '#242E38',
    chart_axis: '#9AA6B2',
    chart_series: ['#79A7D6', '#E0B544', '#9CB26B', '#E06D5E', '#C98972', '#D6BC6A', '#B8C645']
  }
});

const SEMANTIC_WEIGHTS = Object.freeze({
  brand: { strongDark: 0.18, strongLight: 0.24, softDark: 0.78, softLight: 0.88, borderDark: 0.55, borderLight: 0.66 },
  alert: { strongDark: 0.14, strongLight: 0.22, softDark: 0.78, softLight: 0.88, borderDark: 0.55, borderLight: 0.65 },
  positive: { strongDark: 0.15, strongLight: 0.18, softDark: 0.8, softLight: 0.88, borderDark: 0.58, borderLight: 0.68 },
  danger: { strongDark: 0.14, strongLight: 0.2, softDark: 0.8, softLight: 0.89, borderDark: 0.56, borderLight: 0.68 },
  secondary: { strongDark: 0.15, strongLight: 0.18, softDark: 0.8, softLight: 0.89, borderDark: 0.56, borderLight: 0.68 }
});

export function isValidThemeMode(mode) {
  return mode === 'light' || mode === 'lca_green' || mode === 'dark';
}

function parseHexChannels(hex) {
  if (typeof hex !== 'string') {
    throw new Error(`Expected hex color string, received ${typeof hex}.`);
  }
  const clean = hex.trim().replace(/^#/, '');
  if (!/^[0-9a-fA-F]{3}$|^[0-9a-fA-F]{6}$/.test(clean)) {
    throw new Error(`Invalid hex color: "${hex}".`);
  }
  const expanded = clean.length === 3
    ? clean.split('').map(ch => ch + ch).join('')
    : clean;
  return [
    parseInt(expanded.slice(0, 2), 16),
    parseInt(expanded.slice(2, 4), 16),
    parseInt(expanded.slice(4, 6), 16)
  ];
}

function channelsToHex(channels) {
  return '#' + channels
    .map(channel => Math.max(0, Math.min(255, Math.round(channel))).toString(16).padStart(2, '0'))
    .join('')
    .toUpperCase();
}

export function rgba(hex, alpha) {
  const [red, green, blue] = parseHexChannels(hex);
  const clamped = Math.max(0, Math.min(1, Number(alpha)));
  return `rgba(${red}, ${green}, ${blue}, ${clamped})`;
}

export function mixHex(hexA, hexB, weightB = 0.5) {
  const [r1, g1, b1] = parseHexChannels(hexA);
  const [r2, g2, b2] = parseHexChannels(hexB);
  const weight = Math.max(0, Math.min(1, weightB));
  return channelsToHex([
    r1 + (r2 - r1) * weight,
    g1 + (g2 - g1) * weight,
    b1 + (b2 - b1) * weight
  ]);
}

function deriveSemanticScale(merged, role, isDark) {
  const baseHex = merged[role];
  const weights = SEMANTIC_WEIGHTS[role];
  const mixBase = isDark ? merged.surface : '#FFFFFF';
  const mixStrong = isDark ? '#FFFFFF' : '#000000';

  return {
    base: baseHex,
    strong: merged[`${role}_strong`] || mixHex(baseHex, mixStrong, isDark ? weights.strongDark : weights.strongLight),
    soft: merged[`${role}_soft`] || mixHex(baseHex, mixBase, isDark ? weights.softDark : weights.softLight),
    border: merged[`${role}_border`] || mixHex(baseHex, mixBase, isDark ? weights.borderDark : weights.borderLight)
  };
}

export function resolveTheme(mode = 'light', overrides = {}) {
  const normalizedMode = isValidThemeMode(mode) ? mode : 'light';
  const base = DEFAULT_LCA_THEME[normalizedMode];
  const merged = { ...base, ...(overrides?.[normalizedMode] || {}) };
  const isDark = normalizedMode === 'dark' || Boolean(merged.is_dark);

  const brand = deriveSemanticScale(merged, 'brand', isDark);
  const alert = deriveSemanticScale(merged, 'alert', isDark);
  const positive = deriveSemanticScale(merged, 'positive', isDark);
  const danger = deriveSemanticScale(merged, 'danger', isDark);
  const secondary = deriveSemanticScale(merged, 'secondary', isDark);

  return {
    mode: normalizedMode,
    fontSans: overrides?.typography?.font_sans || DEFAULT_LCA_THEME.typography.font_sans,
    brand: brand.base,
    brandStrong: brand.strong,
    brandSoft: brand.soft,
    brandBorder: brand.border,
    brandTextOnFill: isDark ? '#12161B' : '#FFFFFF',
    alert: alert.base,
    alertStrong: alert.strong,
    alertSoft: alert.soft,
    alertBorder: alert.border,
    positive: positive.base,
    positiveStrong: positive.strong,
    positiveSoft: positive.soft,
    positiveBorder: positive.border,
    danger: danger.base,
    dangerStrong: danger.strong,
    dangerSoft: danger.soft,
    dangerBorder: danger.border,
    secondary: secondary.base,
    secondaryStrong: secondary.strong,
    secondarySoft: secondary.soft,
    secondaryBorder: secondary.border,
    accentWarm: merged.accent_warm,
    accentLime: merged.accent_lime,
    canvas: merged.canvas,
    surface: merged.surface,
    surfaceMuted: merged.surface_muted,
    surfaceHover: merged.surface_hover,
    border: merged.border,
    borderSubtle: merged.border_subtle,
    ink: merged.ink,
    inkMuted: merged.ink_muted,
    inkSubtle: merged.ink_subtle,
    chartNeutral1: merged.chart_neutral_1,
    chartNeutral2: merged.chart_neutral_2,
    chartNeutral3: merged.chart_neutral_3,
    chartGrid: merged.chart_grid,
    chartAxis: merged.chart_axis,
    chartSeries: Array.isArray(merged.chart_series) && merged.chart_series.length
      ? merged.chart_series
      : base.chart_series,
    tooltipBg: isDark ? '#141A20' : '#FFFFFF',
    tooltipBorder: merged.border
  };
}

export function themeCssVariables(resolved) {
  return {
    '--lca-font-sans': resolved.fontSans,
    '--lca-brand': resolved.brand,
    '--lca-brand-strong': resolved.brandStrong,
    '--lca-brand-soft': resolved.brandSoft,
    '--lca-brand-border': resolved.brandBorder,
    '--lca-brand-on-fill': resolved.brandTextOnFill,
    '--lca-alert': resolved.alert,
    '--lca-alert-strong': resolved.alertStrong,
    '--lca-alert-soft': resolved.alertSoft,
    '--lca-alert-border': resolved.alertBorder,
    '--lca-positive': resolved.positive,
    '--lca-positive-strong': resolved.positiveStrong,
    '--lca-positive-soft': resolved.positiveSoft,
    '--lca-positive-border': resolved.positiveBorder,
    '--lca-danger': resolved.danger,
    '--lca-danger-strong': resolved.dangerStrong,
    '--lca-danger-soft': resolved.dangerSoft,
    '--lca-danger-border': resolved.dangerBorder,
    '--lca-secondary': resolved.secondary,
    '--lca-secondary-strong': resolved.secondaryStrong,
    '--lca-secondary-soft': resolved.secondarySoft,
    '--lca-secondary-border': resolved.secondaryBorder,
    '--lca-accent-warm': resolved.accentWarm,
    '--lca-accent-lime': resolved.accentLime,
    '--lca-canvas': resolved.canvas,
    '--lca-surface': resolved.surface,
    '--lca-surface-muted': resolved.surfaceMuted,
    '--lca-surface-hover': resolved.surfaceHover,
    '--lca-border': resolved.border,
    '--lca-border-subtle': resolved.borderSubtle,
    '--lca-ink': resolved.ink,
    '--lca-ink-muted': resolved.inkMuted,
    '--lca-ink-subtle': resolved.inkSubtle,
    '--lca-neutral-1': resolved.chartNeutral1,
    '--lca-neutral-2': resolved.chartNeutral2,
    '--lca-neutral-3': resolved.chartNeutral3
  };
}

export function applyThemeToDocument(resolved) {
  if (typeof document === 'undefined') return;
  const root = document.documentElement;
  root.dataset.theme = resolved.mode;
  for (const [name, value] of Object.entries(themeCssVariables(resolved))) {
    root.style.setProperty(name, value);
  }
}

export function buildHeatmapCellStyle(value, maxValue, isPrimary, theme) {
  const ratio = Math.min(1, Number(value || 0) / Math.max(1, Number(maxValue || 1)));
  const alpha = Math.min(0.92, 0.16 + ratio * 0.76);
  if (isPrimary) {
    return {
      backgroundColor: rgba(theme.brand, Number(alpha.toFixed(3))),
      color: alpha > 0.52 ? theme.brandTextOnFill : theme.brandStrong
    };
  }
  const neutralAlpha = Number((alpha * 0.72).toFixed(3));
  return {
    backgroundColor: rgba(theme.chartNeutral3, neutralAlpha),
    color: neutralAlpha > 0.44 ? '#FFFFFF' : theme.ink
  };
}
