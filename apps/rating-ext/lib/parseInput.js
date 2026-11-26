/**
 * Pure parser for textarea group lines (`dd/mm/yyyy<TAB or |>id1 + id2 + ...`).
 */

/**
 * Validate `dd/mm/yyyy` against real calendar dates and return `yyyy-mm-dd` or null.
 * @param {string} dateStr
 * @returns {string|null}
 */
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
 * Parse textarea input into group items, line errors, and overall min/max date range.
 * @param {string} text
 * @returns {{
 *   items: Array<{ lineNumber: number, date: string, isoDate: string, ids: Array<string> }>,
 *   errors: Array<{ lineNumber: number, raw: string, message: string }>,
 *   dateRange: { minIso: string, maxIso: string, minDate: string, maxDate: string } | null
 * }}
 */
export function parseGroupInput(text) {
  const lines = String(text ?? '').split(/\r?\n/);
  const items = [];
  const errors = [];

  for (let i = 0; i < lines.length; i += 1) {
    const raw = lines[i];
    const lineNumber = i + 1;
    if (!raw.trim()) continue;

    const sepMatch = raw.match(/[\t|]/);
    if (!sepMatch) {
      errors.push({
        lineNumber,
        raw,
        message: `Dòng ${lineNumber}: thiếu dấu phân cách TAB hoặc "|" giữa ngày và nhóm ID.`,
      });
      continue;
    }

    const sepIdx = sepMatch.index;
    const datePart = raw.slice(0, sepIdx).trim();
    const idsPart = raw.slice(sepIdx + 1).trim();

    const isoDate = parseDmyToIso(datePart);
    if (!isoDate) {
      errors.push({
        lineNumber,
        raw,
        message: `Dòng ${lineNumber}: ngày "${datePart}" không đúng định dạng dd/mm/yyyy hoặc không tồn tại.`,
      });
      continue;
    }

    if (!idsPart) {
      errors.push({
        lineNumber,
        raw,
        message: `Dòng ${lineNumber}: thiếu danh sách ID lớp.`,
      });
      continue;
    }

    const rawTokens = idsPart.split('+').map((s) => s.trim());
    if (rawTokens.some((tok) => !/^\d+$/.test(tok))) {
      errors.push({
        lineNumber,
        raw,
        message: `Dòng ${lineNumber}: danh sách ID lớp không hợp lệ ("${idsPart}").`,
      });
      continue;
    }

    items.push({
      lineNumber,
      date: datePart,
      isoDate,
      ids: rawTokens,
    });
  }

  let dateRange = null;
  if (items.length > 0) {
    let minItem = items[0];
    let maxItem = items[0];
    for (const item of items) {
      if (item.isoDate < minItem.isoDate) minItem = item;
      if (item.isoDate > maxItem.isoDate) maxItem = item;
    }
    dateRange = {
      minIso: minItem.isoDate,
      maxIso: maxItem.isoDate,
      minDate: minItem.date,
      maxDate: maxItem.date,
    };
  }

  return { items, errors, dateRange };
}
