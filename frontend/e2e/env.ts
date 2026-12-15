import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

export const BACKEND = resolve(import.meta.dirname, '../../backend');
export const PORT = Number(process.env.E2E_PORT ?? 8123);
export const BASE_URL = `http://127.0.0.1:${PORT}`;
/** Test-only credentials for a throw-away database. Never used anywhere else. */
export const ADMIN = { username: 'e2e-admin', password: 'e2e-admin-password-1' };
export const ACCOUNTANT = { username: 'e2e-accountant', password: 'e2e-accountant-password-1' };
export const CLERK = { username: 'e2e-clerk', password: 'e2e-clerk-password-1' };

export function python(): string {
  const candidates = [process.env['TALAGA_PYTHON'], resolve(BACKEND, 'venv/Scripts/python.exe'), resolve(BACKEND, 'venv/bin/python')];
  return candidates.find((p): p is string => !!p && existsSync(p)) ?? 'python';
}
