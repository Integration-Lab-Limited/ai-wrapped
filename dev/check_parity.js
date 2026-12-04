#!/usr/bin/env node
/* Check that web/analyse.js and the Python analyser give identical output on dev/fixtures.

   Usage: node dev/check_parity.js

   Runs both with the same time zone, year and last day, then compares wrapped.draft.json and
   digest.json field by field. Needs node and python3, and no extra packages. */
const fs = require('fs'), os = require('os'), path = require('path'), { execFileSync } = require('child_process');
const root = path.resolve(__dirname, '..');
const analyser = path.join(root, 'plugins/ai-wrapped/skills/ai-wrapped/scripts/analyse_exports.py');
const web = require(path.join(root, 'web/analyse.js'));
const OPTIONS = { tz: 'Pacific/Auckland', year: 2026, until: '2026-11-30' };

const work = fs.mkdtempSync(path.join(os.tmpdir(), 'ai-wrapped-parity-'));
const dir = path.join(root, 'dev/fixtures');
const files = fs.readdirSync(dir).sort().map(f => path.join(dir, f));

function jsonIn(folder) {
  const found = [];
  (function walk(d) {
    fs.readdirSync(d, { withFileTypes: true }).forEach(e => {
      const p = path.join(d, e.name);
      if (e.isDirectory()) walk(p); else if (/\.json$/i.test(e.name)) found.push(p);
    });
  })(folder);
  return found.sort().map(p => ({ name: path.relative(folder, p), data: JSON.parse(fs.readFileSync(p, 'utf8')) }));
}
const exportsList = files.map((file, i) => {
  if (!/\.zip$/i.test(file)) return { docs: [{ name: path.basename(file), data: JSON.parse(fs.readFileSync(file, 'utf8')) }] };
  const to = path.join(work, 'zip' + i);
  execFileSync('python3', ['-c', 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])', file, to]);
  return { docs: jsonIn(to) };
});

execFileSync('python3', [analyser, ...files, '--tz', OPTIONS.tz, '--year', String(OPTIONS.year), '--until', OPTIONS.until, '--out', work]);
const python = { draft: JSON.parse(fs.readFileSync(path.join(work, 'wrapped.draft.json'), 'utf8')), digest: JSON.parse(fs.readFileSync(path.join(work, 'digest.json'), 'utf8')) };
const browser = web.analyse(exportsList, OPTIONS);

function diff(a, b, where, out) {
  if (JSON.stringify(a) === JSON.stringify(b)) return;
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    new Set([...Object.keys(a), ...Object.keys(b)]).forEach(k => diff(a[k], b[k], where + '.' + k, out));
  } else out.push(where + ': python ' + JSON.stringify(a) + ', web ' + JSON.stringify(b));
}
let failed = false;
['draft', 'digest'].forEach(k => {
  const out = []; diff(python[k], browser[k], k, out);
  console.log(k + ': ' + (out.length ? out.length + ' differences\n  ' + out.slice(0, 20).join('\n  ') : 'identical'));
  if (out.length) failed = true;
});
console.log(browser.draft.volume.conversations + ' conversations, ' + browser.draft.volume.messages + ' messages');
fs.rmSync(work, { recursive: true, force: true });
process.exit(failed ? 1 : 0);
