import test from 'node:test';
import assert from 'node:assert/strict';
import { buildGsheetsBatch, buildSyncPlan } from '../src/syncLib.js';

function makeRow(date, id, tb = '') {
  const r = new Array(12).fill('');
  r[2] = date;
  r[3] = id;
  r[11] = tb;
  return r;
}

test('buildSyncPlan detects empty TB rows, filters date range, and preserves row numbers', () => {
  const sheet = {
    values: [
      makeRow('Ngày đánh giá', 'ID', 'TB'),
      makeRow('15/11/2026', '946', '4,80'),
      makeRow('16/11/2026', '922 + 924 + 926 + 929', ''),
      makeRow('16/11/2026', '930 + 933 + 943 +  938', '4,60'),
      makeRow('17/11/2026', '939+ 942 ', ''),
      makeRow('18/11/2026', '947', ''),
    ],
  };

  const plan = buildSyncPlan(sheet, { fromIso: '2026-11-16', toIso: '2026-11-17' });
  assert.equal(plan.pendingRows.length, 2);
  assert.equal(plan.pendingRows[0].rowNumber, 3);
  assert.deepEqual(plan.pendingRows[0].ids, ['922', '924', '926', '929']);
  assert.equal(plan.pendingRows[1].rowNumber, 5);
  assert.deepEqual(plan.pendingRows[1].ids, ['939', '942']);
  assert.deepEqual(plan.dateRange, { minIso: '2026-11-16', maxIso: '2026-11-17' });

  const withOverwrite = buildSyncPlan(sheet, {
    fromIso: '2026-11-16',
    toIso: '2026-11-16',
    overwrite: true,
  });
  assert.equal(withOverwrite.pendingRows.length, 2);
});

test('buildGsheetsBatch skips warning rows by default and supports includeWarnings=true', () => {
  const pendingRows = [
    { rowNumber: 804, date: '16/11/2026', isoDate: '2026-11-16', ids: ['922', '924', '926', '929'] },
    { rowNumber: 808, date: '17/11/2026', isoDate: '2026-11-17', ids: ['939', '942', '999'] }, // missing 999 -> warning
    { rowNumber: 810, date: '17/11/2026', isoDate: '2026-11-17', ids: ['913', '912', '919', '917'] },
    { rowNumber: 811, date: '18/11/2026', isoDate: '2026-11-18', ids: ['999'] }, // empty -> no data
  ];

  const lessons = {
    data: {
      surveyLessons: [
        { id: 1, classId: 922, ratingAverage: 4.6, lessonStartTime: '2026-11-16 20:15:00' },
        { id: 2, classId: 924, ratingAverage: 4.5, lessonStartTime: '2026-11-16 20:15:00' },
        { id: 3, classId: 926, ratingAverage: 4.5, lessonStartTime: '2026-11-16 20:15:00' },
        { id: 4, classId: 929, ratingAverage: 4.5, lessonStartTime: '2026-11-16 20:15:00' },
        { id: 5, classId: 939, ratingAverage: 4.7, lessonStartTime: '2026-11-17 19:15:00' },
        { id: 6, classId: 942, ratingAverage: 4.6, lessonStartTime: '2026-11-17 19:15:00' },
        { id: 7, classId: 913, ratingAverage: 4.7, lessonStartTime: '2026-11-17 20:15:00' },
        { id: 8, classId: 912, ratingAverage: 4.6, lessonStartTime: '2026-11-17 20:15:00' },
        { id: 9, classId: 919, ratingAverage: 4.7, lessonStartTime: '2026-11-17 20:15:00' },
        { id: 10, classId: 917, ratingAverage: 4.7, lessonStartTime: '2026-11-17 20:15:00' },
      ],
    },
  };

  // Default: row 808 (THIẾU_LỚP: 999) held back
  const safeRes = buildGsheetsBatch(pendingRows, lessons);
  assert.deepEqual(safeRes.batchOps, [
    { op: 'write', range: 'RAW!L804', data: [[4.525]] },
    { op: 'write', range: 'RAW!L810', data: [[4.675]] },
  ]);
  assert.equal(safeRes.report[1].skippedDueToWarning, true);
  assert.ok(safeRes.previewTable.includes('Tạm giữ lại (Thiếu dữ liệu lớp 999)'));
  assert.equal(safeRes.report[0].displayComma, '4,53');
  assert.equal(safeRes.report[2].displayComma, '4,68');

  // With includeWarnings=true: row 808 included, row 811 still excluded (null)
  const forcedRes = buildGsheetsBatch(pendingRows, lessons, { includeWarnings: true });
  assert.deepEqual(forcedRes.batchOps, [
    { op: 'write', range: 'RAW!L804', data: [[4.525]] },
    { op: 'write', range: 'RAW!L808', data: [[4.65]] },
    { op: 'write', range: 'RAW!L810', data: [[4.675]] },
  ]);
  assert.ok(forcedRes.previewTable.includes('| 808 | 17/11/2026 | 939 + 942 + 999 | 4.7, 4.6, - | 4,65 | Điền kèm lưu ý (Thiếu dữ liệu lớp 999)'));
  assert.ok(forcedRes.previewTable.includes('| 811 | 18/11/2026 | 999 | - | - | Tạm giữ lại (Thiếu dữ liệu lớp 999; Chưa có dữ liệu điểm) |'));
});

test('buildSyncPlan limits pending rows to recent N days when days option is provided', () => {
  const sheet = {
    values: [
      makeRow('Ngày đánh giá', 'ID', 'TB'),
      makeRow('02/06/2026', '764 + 768', ''),
      makeRow('15/11/2026', '922', ''),
      makeRow('25/11/2026', '931 + 935', ''),
    ],
  };

  const plan = buildSyncPlan(sheet, {
    days: 14,
    referenceDate: new Date(2026, 10, 26), // 2026-11-26 -> window 2026-11-13..2026-11-26
  });
  assert.equal(plan.pendingRows.length, 2);
  assert.deepEqual(
    plan.pendingRows.map((r) => r.rowNumber),
    [3, 4]
  );
  assert.deepEqual(plan.dateRange, { minIso: '2026-11-15', maxIso: '2026-11-25' });
});
