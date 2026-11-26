import { calculateAllGroups, formatAverage, roundHalfUp } from '../../rating-ext/lib/calculator.js';

function parseDmyToIso(dateStr) {
  const m = String(dateStr ?? '').trim().match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if (!m) return null;
  const day = Number(m[1]);
  const month = Number(m[2]);
  const year = Number(m[3]);
  const dt = new Date(Date.UTC(year, month - 1, day));
  if (
    dt.getUTCFullYear() !== year ||
    dt.getUTCMonth() !== month - 1 ||
    dt.getUTCDate() !== day
  ) {
    return null;
  }
  return `${m[3]}-${m[2]}-${m[1]}`;
}

/**
 * Normalize sheet JSON from `gsheets readonly read ... --json` into 2D rows.
 * @param {unknown} sheetJson
 * @returns {Array<Array<unknown>>}
 */
export function extractSheetRows(sheetJson) {
  if (Array.isArray(sheetJson)) return sheetJson;
  if (sheetJson && Array.isArray(sheetJson.values)) return sheetJson.values;
  if (sheetJson && Array.isArray(sheetJson.rows)) return sheetJson.rows;
  throw new Error('Dữ liệu Sheet JSON không hợp lệ (cần mảng 2 chiều hoặc { values: [...] })');
}

/**
 * Normalize lessons JSON from array or GraphQL response wrapper.
 * @param {unknown} lessonsJson
 * @returns {Array<object>}
 */
export function extractLessons(lessonsJson) {
  if (Array.isArray(lessonsJson)) return lessonsJson;
  if (lessonsJson?.data?.surveyLessons && Array.isArray(lessonsJson.data.surveyLessons)) {
    return lessonsJson.data.surveyLessons;
  }
  if (Array.isArray(lessonsJson?.surveyLessons)) {
    return lessonsJson.surveyLessons;
  }
  throw new Error('Dữ liệu lessons JSON không hợp lệ');
}

/**
 * Scan RAW!A1:L rows and find rows that need TB populated.
 * Columns: C (index 2) = Ngày đánh giá, D (index 3) = ID, L (index 11) = TB.
 */
export function buildSyncPlan(sheetJson, { fromIso, toIso, overwrite = false } = {}) {
  const rows = extractSheetRows(sheetJson);
  const pendingRows = [];
  const skippedInvalid = [];

  for (let i = 1; i < rows.length; i += 1) {
    const row = rows[i] || [];
    const rowNumber = i + 1;
    const date = String(row[2] ?? '').trim();
    const idRaw = String(row[3] ?? '').trim();
    const currentTb = String(row[11] ?? '').trim();

    if (!date && !idRaw) continue;

    const isoDate = parseDmyToIso(date);
    if (!isoDate) {
      skippedInvalid.push({ rowNumber, reason: `Ngày không hợp lệ: "${date}"` });
      continue;
    }

    if (fromIso && isoDate < fromIso) continue;
    if (toIso && isoDate > toIso) continue;
    if (!overwrite && currentTb !== '') continue;

    if (!idRaw) {
      skippedInvalid.push({ rowNumber, reason: 'Thiếu cột ID' });
      continue;
    }

    const ids = idRaw.split('+').map((s) => s.trim());
    if (ids.some((id) => !/^\d+$/.test(id))) {
      skippedInvalid.push({ rowNumber, reason: `Cột ID không hợp lệ: "${idRaw}"` });
      continue;
    }

    pendingRows.push({ rowNumber, date, isoDate, ids });
  }

  let dateRange = null;
  if (pendingRows.length > 0) {
    let minIso = pendingRows[0].isoDate;
    let maxIso = pendingRows[0].isoDate;
    for (const r of pendingRows) {
      if (r.isoDate < minIso) minIso = r.isoDate;
      if (r.isoDate > maxIso) maxIso = r.isoDate;
    }
    dateRange = { minIso, maxIso };
  }

  return { pendingRows, skippedInvalid, dateRange };
}

/**
 * Calculate TB for pending rows and output `gsheets mutate batch` operations.
 */
export function buildGsheetsBatch(pendingRows, lessonsJson, sheetName = 'RAW') {
  const lessons = extractLessons(lessonsJson);
  const calculated = calculateAllGroups(pendingRows, lessons);

  const batchOps = [];
  const report = [];

  for (let i = 0; i < pendingRows.length; i += 1) {
    const row = pendingRows[i];
    const res = calculated[i];

    const numericValue =
      res.average === null ? null : Number(roundHalfUp(res.average, 6));

    if (numericValue !== null) {
      batchOps.push({
        op: 'write',
        range: `${sheetName}!L${row.rowNumber}`,
        data: [[numericValue]],
      });
    }

    report.push({
      rowNumber: row.rowNumber,
      date: row.date,
      ids: row.ids,
      numericValue,
      displayComma: formatAverage(res.average, { useComma: true }),
      warnings: res.warnings,
    });
  }

  return { batchOps, report };
}
