#!/usr/bin/env node
// Pilot, not a study run: cold-load and typing timings for the archived Stage 2 apps,
// served three ways on one machine in rotating order.
//   bundled   - vanilla app bundled and minified by the benchmark's own productionBundle
//   unbundled - the same vanilla app served as plain module files, as the starter ships
//   react     - the React app from its own production build
// Only the check's metrics run is used (--only with an id that matches no gate).
//   node pilot.mjs <archiveRunsDir> <checkScript> <outFile> [rounds] [apps]
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';

const [runsDir, checkScript, outFile, roundsArg = '2', appsArg = '1,2,3,4'] = process.argv.slice(2);
const rounds = Number(roundsArg);
const apps = appsArg.split(',').map(Number);
const { productionBundle } = await import('../../runner/run.mjs');

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon', '.woff2': 'font/woff2' };
function serve(root) {
  let requests = 0;
  return new Promise((resolve) => {
    const server = http.createServer((request, response) => {
      const urlPath = decodeURIComponent((request.url || '/').split('?')[0]);
      const file = path.join(root, urlPath.endsWith('/') ? `${urlPath}index.html` : urlPath);
      if (!file.startsWith(root + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
        response.writeHead(404);
        response.end('not found');
        return;
      }
      requests += 1;
      response.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
      fs.createReadStream(file).pipe(response);
    });
    server.listen(0, '127.0.0.1', () => resolve({ server, count: () => requests, url: `http://127.0.0.1:${server.address().port}` }));
  });
}

const work = path.dirname(outFile);
function target(variant, app) {
  if (variant === 'react') return { root: path.join(runsDir, `editor-r2-${app}`, 'repo-change2', 'example', 'dist', 'web'), openPath: '/' };
  const repo = path.join(runsDir, `editor-v2-${app}`, 'repo-change2');
  if (variant === 'unbundled') return { root: repo, openPath: '/example/' };
  const out = path.join(work, `bundle-v2-${app}`);
  if (!fs.existsSync(path.join(out, 'index.html'))) productionBundle(path.join(repo, 'example'), out);
  return { root: out, openPath: '/' };
}

const VARIANTS = ['bundled', 'unbundled', 'react'];
const rows = [];
for (let round = 0; round < rounds; round += 1) {
  for (const app of apps) {
    const shift = (round + app) % 3;
    const order = [...VARIANTS.slice(shift), ...VARIANTS.slice(0, shift)];
    for (const variant of order) {
      const { root, openPath } = target(variant, app);
      if (!fs.existsSync(path.join(root, openPath, 'index.html'))) {
        rows.push({ round, app, variant, error: 'no index.html' });
        continue;
      }
      const { server, url, count } = await serve(fs.realpathSync(root));
      const out = path.join(work, `check-${round}-${app}-${variant}.json`);
      fs.rmSync(out, { force: true });
      const load = os.loadavg()[0] / os.cpus().length;
      const started = Date.now();
      // Asynchronous on purpose: the server above lives in this process and must keep answering.
      const run = await new Promise((resolve) => {
        const child = spawn('node', [checkScript, '--url', `${url}${openPath}`, '--stage', 'change2', '--only', 'pilot-matches-no-gate', '--out', out], { stdio: 'ignore' });
        const timer = setTimeout(() => child.kill('SIGKILL'), 10 * 60 * 1000);
        child.on('exit', (status) => { clearTimeout(timer); resolve({ status }); });
      });
      server.close();
      let metrics = null;
      let errors = [];
      try {
        const result = JSON.parse(fs.readFileSync(out, 'utf8'));
        metrics = result.metrics;
        errors = result.errors;
      } catch {
        errors = [`no result file (exit ${run.status})`];
      }
      const row = { round, app, variant, position: order.indexOf(variant), loadPerCore: Math.round(load * 100) / 100, seconds: Math.round((Date.now() - started) / 100) / 10, requests: count(), coldReadyMs: metrics?.coldReadyMs ?? null, typingP75Ms: metrics?.inputToPaintP75Ms ?? null, notes: metrics?.notes ?? [], errors };
      rows.push(row);
      console.log(JSON.stringify(row));
      fs.writeFileSync(outFile, `${JSON.stringify(rows, null, 2)}\n`);
    }
  }
}
const median = (list) => {
  const sorted = [...list].sort((a, b) => a - b);
  const mid = sorted.length >> 1;
  return sorted.length ? (sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2) : null;
};
for (const variant of VARIANTS) {
  const cold = rows.filter((row) => row.variant === variant && row.coldReadyMs > 0).map((row) => row.coldReadyMs);
  const typing = rows.filter((row) => row.variant === variant && row.typingP75Ms > 0).map((row) => row.typingP75Ms);
  console.log(`${variant}: n=${cold.length} cold median ${median(cold)} min ${Math.min(...cold)} max ${Math.max(...cold)} | typing p75 median ${median(typing)}`);
}
