import test from 'node:test';
import assert from 'node:assert/strict';
import {
  calculateAllGroups,
  formatAverage,
  roundHalfUp,
} from '../lib/calculator.js';

function approxEqual(actual, expected, eps = 1e-6) {
  assert.ok(
    actual !== null && Math.abs(actual - expected) < eps,
    `Expected ${actual} to be within ${eps} of ${expected}`
  );
}

const FIXTURE_LESSONS = [
  // 16/11/2026 - 922 + 924 + 926 + 929
  { id: 44115, classId: 922, ratingAverage: 4.6, lessonStartTime: '2026-11-16 20:15:00' },
  { id: 44116, classId: 924, ratingAverage: 4.5, lessonStartTime: '2026-11-16 20:15:00' },
  { id: 44117, classId: 926, ratingAverage: 4.5, lessonStartTime: '2026-11-16 20:15:00' },
  { id: 44118, classId: 929, ratingAverage: 4.5, lessonStartTime: '2026-11-16 20:15:00' },
  // 16/11/2026 - 914 + 915 + 918 + 916
  { id: 44130, classId: 914, ratingAverage: 4.7, lessonStartTime: '2026-11-16 20:15:00' },
  { id: 44133, classId: 915, ratingAverage: 4.6, lessonStartTime: '2026-11-16 20:15:00' },
  { id: 44131, classId: 918, ratingAverage: 4.6, lessonStartTime: '2026-11-16 20:15:00' },
  { id: 44132, classId: 916, ratingAverage: 4.5, lessonStartTime: '2026-11-16 20:15:00' },
  // 17/11/2026 - 939 + 942
  { id: 44138, classId: 939, ratingAverage: 4.7, lessonStartTime: '2026-11-17 19:15:00' },
  { id: 44137, classId: 942, ratingAverage: 4.6, lessonStartTime: '2026-11-17 19:15:00' },
  // 17/11/2026 - 913 + 912 + 919 + 917
  { id: 44156, classId: 913, ratingAverage: 4.7, lessonStartTime: '2026-11-17 20:15:00' },
  { id: 44153, classId: 912, ratingAverage: 4.6, lessonStartTime: '2026-11-17 20:15:00' },
  { id: 44154, classId: 919, ratingAverage: 4.7, lessonStartTime: '2026-11-17 20:15:00' },
  { id: 44155, classId: 917, ratingAverage: 4.7, lessonStartTime: '2026-11-17 20:15:00' },
];

test('4 real fixtures match expected group averages and display formatting', () => {
  const groups = [
    { date: '16/11/2026', ids: ['922', '924', '926', '929'] },
    { date: '16/11/2026', ids: ['914', '915', '918', '916'] },
    { date: '17/11/2026', ids: ['939', '942'] },
    { date: '17/11/2026', ids: ['913', '912', '919', '917'] },
  ];

  const results = calculateAllGroups(groups, FIXTURE_LESSONS);

  approxEqual(results[0].average, 4.525);
  assert.equal(formatAverage(results[0].average), '4,53');
  assert.deepEqual(results[0].warnings, []);

  approxEqual(results[1].average, 4.6);
  assert.equal(formatAverage(results[1].average), '4,60');
  assert.deepEqual(results[1].warnings, []);

  approxEqual(results[2].average, 4.65);
  assert.equal(formatAverage(results[2].average), '4,65');
  assert.deepEqual(results[2].warnings, []);

  approxEqual(results[3].average, 4.675);
  assert.equal(formatAverage(results[3].average), '4,68');
  assert.equal(roundHalfUp(results[3].average, 2), '4.68');
  assert.deepEqual(results[3].warnings, []);
});

test('deduplicates repeated lesson id from overlapping pages', () => {
  const duplicated = [
    ...FIXTURE_LESSONS,
    { id: 44138, classId: 939, ratingAverage: 4.7, lessonStartTime: '2026-11-17 19:15:00' },
  ];
  const [res] = calculateAllGroups(
    [{ date: '17/11/2026', ids: ['939', '942'] }],
    duplicated
  );
  approxEqual(res.average, 4.65);
  assert.deepEqual(res.warnings, []);
});

test('handles class with multiple sessions in the same day (ignores null session)', () => {
  const lessons = [
    { id: 1, classId: '939', ratingAverage: 4.8, lessonStartTime: '2026-11-17 10:00:00' },
    { id: 2, classId: '939', ratingAverage: 4.4, lessonStartTime: '2026-11-17 15:00:00' },
    { id: 3, classId: '939', ratingAverage: null, lessonStartTime: '2026-11-17 18:00:00' },
    { id: 4, classId: 942, ratingAverage: 4.4, lessonStartTime: '2026-11-17 19:15:00' },
  ];
  const [res] = calculateAllGroups([{ date: '17/11/2026', ids: ['939', '942'] }], lessons);
  // Class 939 mean = (4.8 + 4.4) / 2 = 4.6; group mean = (4.6 + 4.4) / 2 = 4.5
  approxEqual(res.average, 4.5);
  assert.ok(res.warnings.some((w) => w.startsWith('NHIỀU_BUỔI')));
});

test('handles missing class and null-only class without dropping remaining classes', () => {
  const lessons = [
    { id: 1, classId: 922, ratingAverage: 4.6, lessonStartTime: '2026-11-16 20:15:00' },
    { id: 2, classId: 924, ratingAverage: null, lessonStartTime: '2026-11-16 20:15:00' },
  ];
  const [res] = calculateAllGroups(
    [{ date: '16/11/2026', ids: ['922', '924', '999'] }],
    lessons
  );
  approxEqual(res.average, 4.6);
  assert.deepEqual(res.warnings, ['THIẾU_LỚP: 924', 'THIẾU_LỚP: 999']);
});

test('returns null average and KHÔNG_CÓ_DỮ_LIỆU when no class has ratings', () => {
  const lessons = [
    { id: 1, classId: 922, ratingAverage: null, lessonStartTime: '2026-11-16 20:15:00' },
  ];
  const [res] = calculateAllGroups([{ date: '16/11/2026', ids: ['922', '924'] }], lessons);
  assert.equal(res.average, null);
  assert.equal(formatAverage(res.average), '');
  assert.deepEqual(res.warnings, ['THIẾU_LỚP: 922', 'THIẾU_LỚP: 924', 'KHÔNG_CÓ_DỮ_LIỆU']);
});
