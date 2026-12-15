/**
 * Playwright's webServer: builds a throw-away DB from the anonymised fixture, runs `migrate` and
 * `create-admin` (password piped as two lines), then runs the real backend, which also serves frontend/dist.
 * The Accountant and the Clerk are created by e2e/global-setup.ts through the API.
 */
import { execFileSync, spawn } from 'node:child_process';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { ADMIN, BACKEND, PORT, python } from './env.ts';

const dir = mkdtempSync(join(tmpdir(), 'alomda-e2e-'));
const db = join(dir, 'e2e.db');
const env = {
  ...process.env,
  TALAGA_DATABASE_URL: `sqlite:///${db.replaceAll('\\', '/')}`,
  TALAGA_BACKUP_DIR: join(dir, 'backups'),
  TALAGA_SECRET_KEY: 'e2e-only-secret-key-not-for-anything-else',
  TALAGA_COOKIE_SECURE: 'false',
  TALAGA_LOGIN_MAX_ATTEMPTS: '1000',
  TALAGA_LOGIN_ACCOUNT_MAX_ATTEMPTS: '1000',
  TALAGA_LOGIN_IP_MAX_ATTEMPTS: '1000',
  PYTHONIOENCODING: 'utf-8',
};
const run = (args: string[], input?: string) =>
  execFileSync(python(), args, { cwd: BACKEND, env, input, stdio: ['pipe', 'inherit', 'inherit'] });

run([join(import.meta.dirname, 'build_db.py'), db, process.env['E2E_FIXTURE'] ?? 'real_anonymized']);
run(['-m', 'app.cli', 'migrate']);
run(['-m', 'app.cli', 'create-admin', '--username', ADMIN.username, '--full-name', 'مدير الاختبار', '--force'],
  `${ADMIN.password}\n${ADMIN.password}\n`);

const server = spawn(python(), ['-m', 'uvicorn', 'app.main:create_app', '--factory', '--host', '127.0.0.1', '--port', String(PORT)],
  { cwd: BACKEND, env, stdio: 'inherit' });
const stop = () => { server.kill(); };
process.on('SIGTERM', stop);
process.on('SIGINT', stop);
process.on('exit', stop);
server.on('exit', (code) => { process.exit(code ?? 0); });
