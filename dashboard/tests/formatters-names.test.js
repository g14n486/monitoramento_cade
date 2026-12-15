import test from 'node:test';
import assert from 'node:assert/strict';
import { isNameInList } from '../src/analytics/formatters.js';

test('a short name matches the full published name it begins, word by word', () => {
  assert.equal(isNameInList('LCA Consultores', ['LCA']), true);
  assert.equal(isNameInList('LCA', ['LCA Consultores']), true);
  assert.equal(isNameInList('Ferrés Economia', ['ferres economia']), true);
  assert.equal(isNameInList('LCAX Economia', ['LCA']), false);
  assert.equal(isNameInList('Outra LCA', ['LCA']), false);
});
