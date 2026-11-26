import fs from 'node:fs/promises';
import path from 'node:path';
import { buildGsheetsBatch, buildSyncPlan } from './syncLib.js';

const REPO_ROOT = path.resolve(import.meta.dirname, '..', '..', '..');
const LOG_DIR = path.join(REPO_ROOT, 'logs');
const LOG_FILE = path.join(LOG_DIR, 'rating-sync.log');

async function writeLog(level, message) {
  try {
    await fs.mkdir(LOG_DIR, { recursive: true });
    try {
      const stat = await fs.stat(LOG_FILE);
      if (stat.size > 1_000_000) {
        await fs.rename(LOG_FILE, `${LOG_FILE}.1`);
      }
    } catch {
      // ignore if file does not exist yet
    }
    const line = `${new Date().toISOString()} [${level}] ${message}\n`;
    await fs.appendFile(LOG_FILE, line, 'utf8');
  } catch {
    // never fail CLI execution because of log write error
  }
}

function parseFlags(argv) {
  const args = {};
  const positional = [];
  for (let i = 0; i < argv.length; i += 1) {
    const tok = argv[i];
    if (tok.startsWith('--')) {
      const key = tok.slice(2);
      const next = argv[i + 1];
      if (next !== undefined && !next.startsWith('--')) {
        args[key] = next;
        i += 1;
      } else {
        args[key] = 'true';
      }
    } else {
      positional.push(tok);
    }
  }
  return { positional, args };
}

async function readJsonFile(filePath) {
  const raw = await fs.readFile(filePath, 'utf8');
  return JSON.parse(raw);
}

async function writeOrPrint(data, outPath) {
  const text = JSON.stringify(data, null, 2);
  if (outPath) {
    await fs.mkdir(path.dirname(path.resolve(outPath)), { recursive: true });
    await fs.writeFile(outPath, `${text}\n`, 'utf8');
    return;
  }
  console.log(text);
}

async function main() {
  const { positional, args } = parseFlags(process.argv.slice(2));
  const cmd = positional[0];

  if (cmd === 'plan') {
    if (!args.sheet) throw new Error('Cần --sheet <path-to-raw.json>');
    const sheetJson = await readJsonFile(args.sheet);
    const allDates = args['all-dates'] === 'true';
    const hasExplicitRange = Boolean(args.from || args.to);
    const days = !allDates && !hasExplicitRange ? (args.days ? Number(args.days) : 14) : undefined;
    const plan = buildSyncPlan(sheetJson, {
      fromIso: args.from,
      toIso: args.to,
      days,
      overwrite: args.overwrite === 'true',
    });
    await writeLog(
      'INFO',
      `plan sheet=${args.sheet} from=${args.from || ''} to=${args.to || ''} days=${days || ''} allDates=${allDates} overwrite=${args.overwrite === 'true'} pending=${plan.pendingRows.length} skippedInvalid=${plan.skippedInvalid.length} dateRange=${JSON.stringify(plan.dateRange)}`
    );
    await writeOrPrint(plan, args.out);
    return;
  }

  if (cmd === 'build-batch') {
    if (!args.plan || !args.lessons) {
      throw new Error('Cần --plan <plan.json> và --lessons <lessons.json>');
    }
    const planJson = await readJsonFile(args.plan);
    const pendingRows = Array.isArray(planJson) ? planJson : planJson.pendingRows || [];
    const lessonsJson = await readJsonFile(args.lessons);
    const includeWarnings = args['include-warnings'] === 'true';
    const { batchOps, report, previewTable } = buildGsheetsBatch(pendingRows, lessonsJson, {
      sheetName: args['sheet-name'] || 'RAW',
      includeWarnings,
    });

    const warnings = report
      .filter((r) => r.warnings.length > 0)
      .map((r) => ({ row: r.rowNumber, skipped: r.skippedDueToWarning, warnings: r.warnings }));

    await writeLog(
      'INFO',
      `build-batch pending=${pendingRows.length} writeOps=${batchOps.length} includeWarnings=${includeWarnings} out=${args.out || ''} warnings=${JSON.stringify(warnings)}`
    );

    if (args.out) {
      await fs.mkdir(path.dirname(path.resolve(args.out)), { recursive: true });
      await fs.writeFile(args.out, `${JSON.stringify(batchOps, null, 2)}\n`, 'utf8');
      console.log(JSON.stringify({ writeOps: batchOps.length, includeWarnings, previewTable, report }, null, 2));
    } else {
      console.log(JSON.stringify({ batchOps, includeWarnings, previewTable, report }, null, 2));
    }
    return;
  }

  throw new Error(
    'Cách dùng: cli.js <plan|build-batch> [--sheet ... --from ... --to ... --overwrite --plan ... --lessons ... --include-warnings --out ...]'
  );
}

main().catch(async (err) => {
  await writeLog('ERROR', err?.stack || err?.message || String(err));
  console.error(err.message);
  process.exit(1);
});
