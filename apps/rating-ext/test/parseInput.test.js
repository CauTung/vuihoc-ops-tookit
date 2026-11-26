import test from 'node:test';
import assert from 'node:assert/strict';
import { parseGroupInput } from '../lib/parseInput.js';

test('parses TAB-separated lines pasted from Google Sheets and pipe-separated lines', () => {
  const input = [
    '',
    '16/11/2026\t922 + 924 + 926 + 929',
    '16/11/2026|914 +  915 + 918 + 916',
    '17/11/2026\t939+942 ',
    '17/11/2026 | 946',
    '',
  ].join('\n');

  const res = parseGroupInput(input);
  assert.equal(res.errors.length, 0);
  assert.equal(res.items.length, 4);

  assert.deepEqual(res.items[0], {
    lineNumber: 2,
    date: '16/11/2026',
    isoDate: '2026-11-16',
    ids: ['922', '924', '926', '929'],
  });
  assert.deepEqual(res.items[1].ids, ['914', '915', '918', '916']);
  assert.deepEqual(res.items[2].ids, ['939', '942']);
  assert.deepEqual(res.items[3].ids, ['946']);

  assert.deepEqual(res.dateRange, {
    minIso: '2026-11-16',
    maxIso: '2026-11-17',
    minDate: '16/11/2026',
    maxDate: '17/11/2026',
  });
});

test('reports line-numbered errors for invalid lines without crashing', () => {
  const input = [
    '16/11/2026\t922 + 924',
    '16/11/2026 922 + 924',
    '31/02/2026\t922 + 924',
    '2026-11-16|922',
    '16/11/2026\t',
    '16/11/2026\t922 + abc + ',
  ].join('\n');

  const res = parseGroupInput(input);
  assert.equal(res.items.length, 1);
  assert.equal(res.errors.length, 5);
  assert.deepEqual(
    res.errors.map((e) => e.lineNumber),
    [2, 3, 4, 5, 6]
  );
  assert.ok(res.errors.every((e) => e.message.includes(`Dòng ${e.lineNumber}`)));
});

test('handles empty input cleanly', () => {
  const res = parseGroupInput('   \n\n  ');
  assert.deepEqual(res, { items: [], errors: [], dateRange: null });
});
