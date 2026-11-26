import fs from 'node:fs/promises';
import { buildGsheetsBatch, buildSyncPlan } from './syncLib.js';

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
    const plan = buildSyncPlan(sheetJson, {
      fromIso: args.from,
      toIso: args.to,
      overwrite: args.overwrite === 'true',
    });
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
    const { batchOps, report } = buildGsheetsBatch(
      pendingRows,
      lessonsJson,
      args['sheet-name'] || 'RAW'
    );

    if (args.out) {
      await fs.writeFile(args.out, `${JSON.stringify(batchOps, null, 2)}\n`, 'utf8');
      console.log(JSON.stringify({ writeOps: batchOps.length, report }, null, 2));
    } else {
      console.log(JSON.stringify({ batchOps, report }, null, 2));
    }
    return;
  }

  throw new Error(
    'Cách dùng: cli.js <plan|build-batch> [--sheet ... --from ... --to ... --overwrite --plan ... --lessons ... --out ...]'
  );
}

main().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
