// Runs the page's own check from any folder: digests, then a rebuild from the saved records.
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const run = spawnSync('bash', [fileURLToPath(new URL('./verify.sh', import.meta.url))], { stdio: 'inherit', env: { ...process.env, WITH_BROWSER: '0' } });
process.exitCode = run.status ?? 1;
