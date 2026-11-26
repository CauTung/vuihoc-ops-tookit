import { parseGroupInput } from './lib/parseInput.js';
import { fetchLessonsByDateRange } from './lib/surveyClient.js';
import { calculateAllGroups, formatAverage, roundHalfUp } from './lib/calculator.js';

const inputEl = document.getElementById('input-lines');
const btnCalc = document.getElementById('btn-calc');
const btnCopy = document.getElementById('btn-copy');
const chkComma = document.getElementById('chk-comma');
const statusBox = document.getElementById('status-box');
const errorBox = document.getElementById('error-box');
const tableWrap = document.getElementById('table-wrap');
const previewBody = document.getElementById('preview-body');

/** @type {Array<{ lineNumber: number, date: string, idsText: string, scoresText: string, average: number|null, warnings: string[], isParseError: boolean }>} */
let currentRows = [];

function setStatus(message) {
  if (!message) {
    statusBox.textContent = '';
    statusBox.classList.remove('show');
    return;
  }
  statusBox.textContent = message;
  statusBox.classList.add('show');
}

function setErrors(messages) {
  errorBox.replaceChildren();
  if (!messages || messages.length === 0) {
    errorBox.classList.remove('show');
    return;
  }
  if (messages.length === 1) {
    errorBox.textContent = messages[0];
  } else {
    const title = document.createElement('div');
    title.textContent = `Có ${messages.length} lỗi định dạng dòng:`;
    const ul = document.createElement('ul');
    for (const msg of messages) {
      const li = document.createElement('li');
      li.textContent = msg;
      ul.appendChild(li);
    }
    errorBox.append(title, ul);
  }
  errorBox.classList.add('show');
}

function formatClassScores(classScores) {
  return classScores
    .map((c) => (c.score === null ? '-' : Number(roundHalfUp(c.score, 2)).toString()))
    .join(', ');
}

function renderTable() {
  previewBody.replaceChildren();
  if (currentRows.length === 0) {
    tableWrap.classList.remove('show');
    btnCopy.disabled = true;
    return;
  }

  const useComma = chkComma.checked;
  for (const row of currentRows) {
    const tr = document.createElement('tr');
    if (row.isParseError) {
      tr.classList.add('has-error');
    } else if (row.warnings.length > 0) {
      tr.classList.add('has-warning');
    }

    const tdDate = document.createElement('td');
    tdDate.textContent = row.date;

    const tdIds = document.createElement('td');
    tdIds.textContent = row.idsText;

    const tdScores = document.createElement('td');
    tdScores.textContent = row.scoresText;

    const tdAvg = document.createElement('td');
    tdAvg.className = 'num';
    tdAvg.textContent = formatAverage(row.average, { useComma });

    const tdWarn = document.createElement('td');
    tdWarn.className = 'warn';
    tdWarn.textContent = row.warnings.join('; ');

    tr.append(tdDate, tdIds, tdScores, tdAvg, tdWarn);
    previewBody.appendChild(tr);
  }

  tableWrap.classList.add('show');
  btnCopy.disabled = false;
}

async function handleCalculate() {
  setErrors([]);
  setStatus('');
  currentRows = [];
  renderTable();

  const parsed = parseGroupInput(inputEl.value);
  if (parsed.items.length === 0 && parsed.errors.length === 0) {
    setErrors(['Vui lòng nhập ít nhất 1 dòng dữ liệu.']);
    return;
  }

  if (parsed.errors.length > 0) {
    setErrors(parsed.errors.map((e) => e.message));
    if (parsed.items.length === 0) {
      return;
    }
  }

  btnCalc.disabled = true;
  btnCopy.disabled = true;
  setStatus(
    `Đang tải dữ liệu từ ${parsed.dateRange.minDate} đến ${parsed.dateRange.maxDate}...`
  );

  try {
    const { lessons, totalCount } = await fetchLessonsByDateRange(
      parsed.dateRange.minIso,
      parsed.dateRange.maxIso
    );

    const calculated = calculateAllGroups(parsed.items, lessons);
    const calcByLine = new Map(
      parsed.items.map((item, idx) => [item.lineNumber, calculated[idx]])
    );
    const errByLine = new Map(parsed.errors.map((err) => [err.lineNumber, err]));

    const allLineNumbers = [
      ...parsed.items.map((i) => i.lineNumber),
      ...parsed.errors.map((e) => e.lineNumber),
    ].sort((a, b) => a - b);

    currentRows = allLineNumbers.map((lineNumber) => {
      const err = errByLine.get(lineNumber);
      if (err) {
        return {
          lineNumber,
          date: '',
          idsText: err.raw.trim(),
          scoresText: '',
          average: null,
          warnings: [`LỖI_ĐỊNH_DẠNG (dòng ${lineNumber})`],
          isParseError: true,
        };
      }
      const res = calcByLine.get(lineNumber);
      return {
        lineNumber,
        date: res.date,
        idsText: res.ids.join(' + '),
        scoresText: formatClassScores(res.classScores),
        average: res.average,
        warnings: res.warnings,
        isParseError: false,
      };
    });

    renderTable();
    setStatus(
      `Đã tải ${lessons.length}/${totalCount} buổi học (${parsed.dateRange.minDate} – ${parsed.dateRange.maxDate}).`
    );
  } catch (err) {
    setStatus('');
    setErrors([err?.message || 'Đã xảy ra lỗi không xác định.']);
  } finally {
    btnCalc.disabled = false;
  }
}

async function handleCopy() {
  if (currentRows.length === 0) return;
  const useComma = chkComma.checked;
  const text = currentRows
    .map((row) => formatAverage(row.average, { useComma }))
    .join('\n');

  try {
    await navigator.clipboard.writeText(text);
    setStatus(`Đã copy ${currentRows.length} dòng cột TB vào clipboard.`);
  } catch (err) {
    setErrors([`Không thể copy vào clipboard: ${err?.message || 'lỗi quyền'}`]);
  }
}

btnCalc.addEventListener('click', handleCalculate);
btnCopy.addEventListener('click', handleCopy);
chkComma.addEventListener('change', renderTable);
