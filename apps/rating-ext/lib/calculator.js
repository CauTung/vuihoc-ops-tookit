/**
 * Pure calculation utilities for grouping class lesson ratings by day.
 * No browser APIs or I/O so it runs identically in Node tests and Chrome MV3.
 */

/**
 * Normalize date string ("dd/mm/yyyy" or "yyyy-mm-dd") to "yyyy-mm-dd".
 * @param {string} dateStr
 * @returns {string}
 */
export function toIsoDate(dateStr) {
  const s = String(dateStr ?? '').trim();
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) {
    return s.slice(0, 10);
  }
  const m = s.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if (m) {
    return `${m[3]}-${m[2]}-${m[1]}`;
  }
  throw new Error(`Ngày không hợp lệ: ${dateStr}`);
}

/**
 * Round half-up to `decimals` places, avoiding IEEE-754 artifacts like 4.675 -> 4.67.
 * @param {number} value
 * @param {number} [decimals=2]
 * @returns {string}
 */
export function roundHalfUp(value, decimals = 2) {
  const factor = 10 ** decimals;
  const sign = value < 0 ? -1 : 1;
  const rounded = (sign * Math.round((Math.abs(value) + 1e-12) * factor)) / factor;
  return rounded.toFixed(decimals);
}

/**
 * Format group average for display or clipboard copy.
 * Returns "" when `value` is null/undefined so sheet rows stay aligned.
 * @param {number|null|undefined} value
 * @param {{ useComma?: boolean, decimals?: number }} [options]
 * @returns {string}
 */
export function formatAverage(value, { useComma = true, decimals = 2 } = {}) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '';
  }
  const fixed = roundHalfUp(value, decimals);
  return useComma ? fixed.replace('.', ',') : fixed;
}

/**
 * Deduplicate lessons by `id` and index them by `${isoDate}|${classId}`.
 * @param {Array<object>} lessons
 * @returns {Map<string, Array<object>>}
 */
export function buildLessonIndex(lessons) {
  const seenIds = new Set();
  const index = new Map();

  for (const lesson of lessons || []) {
    if (lesson.id !== null && lesson.id !== undefined) {
      const idKey = String(lesson.id);
      if (seenIds.has(idKey)) continue;
      seenIds.add(idKey);
    }
    const isoDate = String(lesson.lessonStartTime ?? '').slice(0, 10);
    const classId = String(lesson.classId ?? '').trim();
    if (!isoDate || !classId) continue;

    const key = `${isoDate}|${classId}`;
    let list = index.get(key);
    if (!list) {
      list = [];
      index.set(key, list);
    }
    list.push(lesson);
  }

  return index;
}

/**
 * Calculate simple arithmetic mean rating for a single group on one day.
 * @param {{ date: string, ids: Array<string|number> }} group
 * @param {Map<string, Array<object>>} lessonIndex
 */
export function calculateGroupRating(group, lessonIndex) {
  const isoDate = toIsoDate(group.date);
  const normalizedIds = (group.ids || []).map((id) => String(id).trim()).filter(Boolean);

  const classScores = [];
  const validClassScores = [];
  const warnings = [];

  for (const classId of normalizedIds) {
    const matched = lessonIndex.get(`${isoDate}|${classId}`) || [];
    const validRatings = matched
      .map((item) => item.ratingAverage)
      .filter((val) => val !== null && val !== undefined && !Number.isNaN(Number(val)))
      .map(Number);

    if (matched.length === 0 || validRatings.length === 0) {
      classScores.push({ id: classId, score: null, sessionCount: matched.length });
      warnings.push(`THIẾU_LỚP: ${classId}`);
      continue;
    }

    const classAvg = validRatings.reduce((acc, n) => acc + n, 0) / validRatings.length;
    if (matched.length > 1) {
      warnings.push(`NHIỀU_BUỔI: ${classId}`);
    }
    classScores.push({ id: classId, score: classAvg, sessionCount: matched.length });
    validClassScores.push(classAvg);
  }

  let average = null;
  if (validClassScores.length === 0) {
    warnings.push('KHÔNG_CÓ_DỮ_LIỆU');
  } else {
    average = validClassScores.reduce((acc, n) => acc + n, 0) / validClassScores.length;
  }

  return {
    date: group.date,
    isoDate,
    ids: normalizedIds,
    classScores,
    average,
    warnings,
  };
}

/**
 * Calculate ratings for all parsed groups in order.
 * @param {Array<{ date: string, ids: Array<string|number> }>} groups
 * @param {Array<object>} lessons
 */
export function calculateAllGroups(groups, lessons) {
  const index = buildLessonIndex(lessons);
  return groups.map((group) => calculateGroupRating(group, index));
}
