/** After the backend is up: the Admin creates an Accountant and a Data entry clerk through the API. */
import { ACCOUNTANT, ADMIN, BASE_URL, CLERK, NEWBIE } from './env.ts';

class Session {
  private cookies = new Map<string, string>();

  private store(response: Response) {
    for (const line of response.headers.getSetCookie()) {
      const [pair] = line.split(';');
      const [name, ...value] = (pair ?? '').split('=');
      if (name) this.cookies.set(name.trim(), value.join('='));
    }
  }

  async call(method: string, path: string, body?: unknown): Promise<Response> {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (method !== 'GET') {
      if (!this.cookies.has('csrf_token')) this.store(await fetch(`${BASE_URL}/api/auth/csrf`));
      headers['X-CSRF-Token'] = this.cookies.get('csrf_token') ?? '';
    }
    headers['Cookie'] = [...this.cookies].map(([k, v]) => `${k}=${v}`).join('; ');
    const response = await fetch(`${BASE_URL}${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    this.store(response);
    if (!response.ok) throw new Error(`${method} ${path} -> ${response.status} ${await response.text()}`);
    return response;
  }
}

async function createUser(admin: Session, user: Readonly<{ username: string; password: string }>, role: string, fullName: string) {
  const first = `${user.password}-first`;
  await admin.call('POST', '/api/users', { username: user.username, password: first, full_name: fullName, role });
  // A user made by the Admin must change the password first; do it once so the tests can sign in directly.
  const own = new Session();
  await own.call('POST', '/api/auth/login', { username: user.username, password: first });
  await own.call('POST', '/api/auth/change-password', { current_password: first, new_password: user.password });
}

export default async function globalSetup() {
  const admin = new Session();
  await admin.call('POST', '/api/auth/login', { username: ADMIN.username, password: ADMIN.password });
  await createUser(admin, ACCOUNTANT, 'accountant', 'محاسب الاختبار');
  await createUser(admin, CLERK, 'clerk', 'موظف الاختبار');
  await admin.call('POST', '/api/users', { username: NEWBIE.username, password: NEWBIE.first, full_name: 'مستخدم جديد', role: 'clerk' });
}
