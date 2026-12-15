import test from 'node:test';
import assert from 'node:assert/strict';
import {
  LCA_THMX_PALETTE,
  DEFAULT_LCA_THEME,
  resolveTheme,
  themeCssVariables,
  buildHeatmapCellStyle,
  rgba
} from '../src/lca-theme.js';

test('exposes exact swatches from lca-theme.thmx', () => {
  assert.equal(LCA_THMX_PALETTE.dk1, '#000000');
  assert.equal(LCA_THMX_PALETTE.lt1, '#FFFFFF');
  assert.equal(LCA_THMX_PALETTE.dk2, '#BF9000');
  assert.equal(LCA_THMX_PALETTE.lt2, '#56612B');
  assert.equal(LCA_THMX_PALETTE.accent1, '#B02817');
  assert.equal(LCA_THMX_PALETTE.accent2, '#98A400');
  assert.equal(LCA_THMX_PALETTE.accent3, '#DCFA00');
  assert.equal(LCA_THMX_PALETTE.accent4, '#325A87');
  assert.equal(LCA_THMX_PALETTE.accent5, '#793722');
  assert.equal(LCA_THMX_PALETTE.accent6, '#B89A3B');
});

test('resolves light and dark colorschemes and honors user overrides', () => {
  const light = resolveTheme('light');
  assert.equal(light.mode, 'light');
  assert.equal(light.brand, DEFAULT_LCA_THEME.light.brand);
  assert.equal(light.alert, DEFAULT_LCA_THEME.light.alert);

  const custom = resolveTheme('light', {
    light: { brand: '#B02817', alert: '#56612B' }
  });
  assert.equal(custom.brand, '#B02817');
  assert.equal(custom.alert, '#56612B');
  // Derived tints automatically adapt to the overridden brand color
  assert.notEqual(custom.brandSoft, light.brandSoft);
  assert.notEqual(custom.brandBorder, light.brandBorder);

  const dark = resolveTheme('dark');
  assert.equal(dark.mode, 'dark');
  assert.notEqual(dark.canvas, light.canvas);
  assert.notEqual(dark.surface, light.surface);
});

test('derives positive, danger, and secondary semantic scales from overrides', () => {
  const base = resolveTheme('light');
  const overridden = resolveTheme('light', {
    light: { positive: '#116622', danger: '#991111', secondary: '#442266' }
  });

  assert.equal(overridden.positive, '#116622');
  assert.notEqual(overridden.positiveSoft, base.positiveSoft);
  assert.notEqual(overridden.positiveBorder, base.positiveBorder);

  assert.equal(overridden.danger, '#991111');
  assert.notEqual(overridden.dangerSoft, base.dangerSoft);

  assert.equal(overridden.secondary, '#442266');
  assert.notEqual(overridden.secondaryStrong, base.secondaryStrong);
});

test('resolves lca_green preset using official LCA green palette and honors overrides', () => {
  const green = resolveTheme('lca_green');
  assert.equal(green.mode, 'lca_green');
  assert.equal(green.brand, '#56612B');
  assert.equal(green.accentLime, '#98A400');
  assert.equal(green.brandTextOnFill, '#FFFFFF');

  const customGreen = resolveTheme('lca_green', {
    lca_green: { brand: '#98A400' }
  });
  assert.equal(customGreen.brand, '#98A400');
  assert.notEqual(customGreen.brandSoft, green.brandSoft);
});

test('generates CSS custom properties for the full colorscheme', () => {
  const resolved = resolveTheme('light');
  const vars = themeCssVariables(resolved);
  assert.equal(vars['--lca-brand'], resolved.brand);
  assert.equal(vars['--lca-alert'], resolved.alert);
  assert.equal(vars['--lca-canvas'], resolved.canvas);
  assert.equal(vars['--lca-surface'], resolved.surface);
  assert.equal(vars['--lca-ink'], resolved.ink);
  assert.ok(vars['--lca-font-sans'].includes('Poppins'));
});

test('builds heatmap cell styles using the active theme brand and neutral colors', () => {
  const theme = resolveTheme('light', { light: { brand: '#B02817' } });
  const primaryHigh = buildHeatmapCellStyle(14, 14, true, theme);
  const primaryLow = buildHeatmapCellStyle(1, 14, true, theme);
  const secondary = buildHeatmapCellStyle(7, 14, false, theme);

  assert.ok(primaryHigh.backgroundColor.startsWith('rgba(176, 40, 23,'));
  assert.equal(primaryHigh.color, '#FFFFFF');
  assert.equal(primaryLow.color, theme.brandStrong);
  assert.ok(secondary.backgroundColor.startsWith('rgba('));
});

test('converts valid hex strings to rgba and rejects malformed hex', () => {
  assert.equal(rgba('#325A87', 0.5), 'rgba(50, 90, 135, 0.5)');
  assert.equal(rgba('#fff', 0.25), 'rgba(255, 255, 255, 0.25)');
  assert.throws(() => rgba('not-a-color', 0.5), /hex/i);
});
