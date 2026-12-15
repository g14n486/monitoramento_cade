import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { ICON_PATHS } from '../src/icons.js';

test('index.html uses explicit closing tags for all Vue custom elements', () => {
  const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
  const selfClosingUiIcon = /<ui-icon\b(?:[^"'>]|"[^"]*"|'[^']*')*\/>/;
  const selfClosingChartBox = /<e-chart-box\b(?:[^"'>]|"[^"]*"|'[^']*')*\/>/;

  assert.equal(selfClosingUiIcon.test(html), false, 'Found self-closing <ui-icon /> in index.html');
  assert.equal(selfClosingChartBox.test(html), false, 'Found self-closing <e-chart-box /> in index.html');
  assert.ok(html.includes('</ui-icon>'));
  assert.ok(html.includes('</e-chart-box>'));
});

test('all static ui-icon names in index.html exist in ICON_PATHS', () => {
  const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
  const matches = [...html.matchAll(/<ui-icon\b[^>]*\bname="([a-z0-9-]+)"/g)].map(m => m[1]);
  const missing = [...new Set(matches)].filter(name => !(name in ICON_PATHS));

  assert.deepEqual(missing, [], `Missing icons in ICON_PATHS: ${missing.join(', ')}`);
});

test('all CSS custom properties referenced in src/style.css are defined in :root', () => {
  const css = fs.readFileSync(new URL('../src/style.css', import.meta.url), 'utf8');
  const defined = new Set([...css.matchAll(/--([a-z0-9-]+)\s*:/g)].map(m => m[1]));
  const referenced = new Set([...css.matchAll(/var\(--([a-z0-9-]+)\)/g)].map(m => m[1]));
  const missing = [...referenced].filter(token => !defined.has(token));

  assert.deepEqual(missing, [], `Undefined CSS variables in src/style.css: ${missing.join(', ')}`);
});

test('index.html has balanced HTML tags and single company modal', () => {
  const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
  const modalCount = (html.match(/class="company-modal-backdrop"/g) || []).length;
  assert.equal(modalCount, 1);

  const bodyOnly = html.replace(/<script\b[^>]*>[\s\S]*?<\/script>/g, '');
  const voidTags = new Set(['meta', 'link', 'input', 'br', 'hr', 'img']);
  const stack = [];
  for (const tagMatch of bodyOnly.matchAll(/<\/?([a-zA-Z0-9-]+)\b[^>]*>/g)) {
    const full = tagMatch[0];
    const tag = tagMatch[1].toLowerCase();
    if (voidTags.has(tag) || full.endsWith('/>')) continue;
    if (full.startsWith('</')) {
      const top = stack.pop();
      assert.equal(top, tag, `Mismatched closing </${tag}> (expected </${top}>)`);
    } else {
      stack.push(tag);
    }
  }
  assert.deepEqual(stack, []);
});

test('popups open as side panels that leave the dashboard visible: no screen-wide scrim', () => {
  const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
  const css = fs.readFileSync(new URL('../src/style.css', import.meta.url), 'utf8');
  assert.doesNotMatch(html, /class="overlay-scrim"/, 'the dossier still darkens the whole screen');
  for (const panel of ['.modal-backdrop', '.company-modal-backdrop']) {
    const rule = css.match(new RegExp(`\\n\\${panel} \\{([^}]*)\\}`))?.[1] || '';
    assert.doesNotMatch(rule, /inset:\s*0;/, `${panel} still covers the whole screen`);
    assert.doesNotMatch(rule, /overlay-scrim|backdrop-filter/, `${panel} still dims the dashboard`);
  }
});
