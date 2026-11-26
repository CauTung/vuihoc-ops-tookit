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

function shiftIsoDays(isoDate, deltaDays) {
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + deltaDays));
  const yy = String(dt.getUTCFullYear()).padStart(4, '0');
  const mm = String(dt.getUTCMonth() + 1).padStart(2, '0');
  const dd = String(dt.getUTCDate()).padStart(2, '0');
  return `${yy}-${mm}-${dd}`;
}

function getLocalTodayIso(refDate = new Date()) {
  const yy = String(refDate.getFullYear()).padStart(4, '0');
  const mm = String(refDate.getMonth() + 1).padStart(2, '0');
  const dd = String(refDate.getDate()).padStart(2, '0');
  return `${yy}-${mm}-${dd}`;
}

/**
 * Scan RAW!A1:L rows and find rows that need TB populated.
 * Columns: C (index 2) = Ngày đánh giá, D (index 3) = ID, L (index 11) = TB.
 */
export function buildSyncPlan(
  sheetJson,
  { fromIso, toIso, days, referenceDate, overwrite = false } = {}
) {
  let effectiveFrom = fromIso;
  let effectiveTo = toIso;
  if (!effectiveFrom && !effectiveTo && Number.isFinite(days) && days > 0) {
    effectiveTo = getLocalTodayIso(referenceDate);
    effectiveFrom = shiftIsoDays(effectiveTo, -(Math.floor(days) - 1));
  }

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

    if (effectiveFrom && isoDate < effectiveFrom) continue;
    if (effectiveTo && isoDate > effectiveTo) continue;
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

  return {
    pendingRows,
    skippedInvalid,
    dateRange,
    appliedWindow: {
      fromIso: effectiveFrom || null,
      toIso: effectiveTo || null,
      days: !fromIso && !toIso && Number.isFinite(days) && days > 0 ? Math.floor(days) : null,
    },
  };
}

function formatFriendlyWarning(w) {
  if (w.startsWith('THIẾU_LỚP:')) {
    return `Thiếu dữ liệu lớp ${w.slice('THIẾU_LỚP:'.length).trim()}`;
  }
  if (w.startsWith('NHIỀU_BUỔI:')) {
    return `Lớp ${w.slice('NHIỀU_BUỔI:'.length).trim()} có nhiều buổi (đã lấy TB)`;
  }
  if (w === 'KHÔNG_CÓ_DỮ_LIỆU') {
    return 'Chưa có dữ liệu điểm';
  }
  return w;
}

/**
 * Format report rows as a readable Markdown preview table for non-tech users.
 * @param {Array<object>} report
 * @returns {string}
 */
export function formatPreviewTable(report) {
  if (!report || report.length === 0) {
    return '(Không có dòng nào cần cập nhật)';
  }
  const lines = [
    '| Dòng | Ngày | Nhóm lớp | Điểm từng lớp | Điểm TB | Trạng thái |',
    '|---:|---|---|---|---:|---|',
  ];
  for (const r of report) {
    const friendly = (r.warnings || []).map(formatFriendlyWarning).join('; ');
    const note = !r.willWrite
      ? `Tạm giữ lại (${friendly || 'Chưa có dữ liệu điểm'})`
      : r.warnings.length > 0
        ? `Điền kèm lưu ý (${friendly})`
        : 'Sẵn sàng điền';
    lines.push(
      `| ${r.rowNumber} | ${r.date} | ${r.ids.join(' + ')} | ${r.classScoresText} | ${r.displayComma || '-'} | ${note} |`
    );
  }
  return lines.join('\n');
}

/**
 * Calculate TB for pending rows and output `gsheets mutate batch` operations.
 * By default (`includeWarnings: false`), rows with any warning are held back from `batchOps`.
 */
export function buildGsheetsBatch(pendingRows, lessonsJson, options = {}) {
  const normalizedOpts =
    typeof options === 'string'
      ? { sheetName: options, includeWarnings: false }
      : { sheetName: 'RAW', includeWarnings: false, ...options };

  const { sheetName, includeWarnings } = normalizedOpts;
  const lessons = extractLessons(lessonsJson);
  const calculated = calculateAllGroups(pendingRows, lessons);

  const batchOps = [];
  const report = [];

  for (let i = 0; i < pendingRows.length; i += 1) {
    const row = pendingRows[i];
    const res = calculated[i];

    const numericValue =
      res.average === null ? null : Number(roundHalfUp(res.average, 6));

    const hasWarnings = res.warnings.length > 0;
    const willWrite = numericValue !== null && (!hasWarnings || includeWarnings);

    if (willWrite) {
      batchOps.push({
        op: 'write',
        range: `${sheetName}!L${row.rowNumber}`,
        data: [[numericValue]],
      });
    }

    const classScoresText = res.classScores
      .map((c) => (c.score === null ? '-' : Number(roundHalfUp(c.score, 2)).toString()))
      .join(', ');

    report.push({
      rowNumber: row.rowNumber,
      date: row.date,
      ids: row.ids,
      classScoresText,
      numericValue,
      displayComma: formatAverage(res.average, { useComma: true }),
      warnings: res.warnings,
      willWrite,
      skippedDueToWarning: numericValue !== null && hasWarnings && !includeWarnings,
    });
  }

  return {
    batchOps,
    report,
    previewTable: formatPreviewTable(report),
  };
}
