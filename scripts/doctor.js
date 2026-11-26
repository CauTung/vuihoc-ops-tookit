import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const REPO_ROOT = path.resolve(import.meta.dirname, '..');

function checkNode() {
  const major = Number(process.versions.node.split('.')[0]);
  return { ok: major >= 20, version: `v${process.versions.node}` };
}

function checkPython() {
  for (const cmd of ['python3', 'python']) {
    try {
      const out = execFileSync(cmd, ['--version'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
      const m = out.match(/(\d+)\.(\d+)\.(\d+)/);
      if (m) {
        const major = Number(m[1]);
        const minor = Number(m[2]);
        if (major > 3 || (major === 3 && minor >= 9)) {
          return { ok: true, cmd, version: out };
        }
      }
    } catch {
      // try next candidate
    }
  }
  return { ok: false, cmd: null, version: 'not found (>= 3.9 required)' };
}

function ensureWritableDirs(dirs) {
  const results = [];
  for (const rel of dirs) {
    const abs = path.join(REPO_ROOT, rel);
    try {
      fs.mkdirSync(abs, { recursive: true });
      fs.accessSync(abs, fs.constants.W_OK);
      results.push({ dir: rel, ok: true });
    } catch (err) {
      results.push({ dir: rel, ok: false, error: err.message });
    }
  }
  return results;
}

function main() {
  const nodeRes = checkNode();
  const pyRes = checkPython();
  const dirRes = ensureWritableDirs(['tmp', 'output', 'logs']);

  const report = {
    os: `${process.platform} (${process.arch})`,
    repoRoot: REPO_ROOT,
    node: nodeRes,
    python: pyRes,
    directories: dirRes,
    agyChecklist: [
      'Plugins AGY App: kiểm tra gsheets (bắt buộc) và gdrive (khi dùng link Google Drive)',
      'MCP trình duyệt: cài chrome-devtools-mcp chế độ profile riêng (không --auto-connect)',
      'Đăng nhập sẵn 1 lần trong Chrome của MCP: https://survey.vuihoc.vn và https://vuihoc.vn',
    ],
  };

  console.log(JSON.stringify(report, null, 2));
  const allOk = nodeRes.ok && pyRes.ok && dirRes.every((d) => d.ok);
  process.exit(allOk ? 0 : 1);
}

main();
