import { expect, test, type Page } from '@playwright/test';
import { ACCOUNTANT, ADMIN, CLERK } from './env.ts';

const ROLES = [
  { name: 'admin', user: ADMIN, path: '/entries', heading: 'دخول' },
  { name: 'clerk', user: CLERK, path: '/entries', heading: 'دخول' },
  { name: 'accountant', user: ACCOUNTANT, path: '/review-queue', heading: 'قائمة المراجعة' },
] as const;

async function signIn(page: Page, user: { username: string; password: string }) {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible();
  await page.getByLabel('اسم المستخدم').fill(user.username);
  await page.getByLabel('كلمة المرور').fill(user.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
}

for (const role of ROLES) {
  test(`${role.name} signs in, lands on its page and signs out`, async ({ page }) => {
    await signIn(page, role.user);
    await expect(page).toHaveURL(new RegExp(`${role.path}$`));
    await expect(page.getByRole('heading', { name: role.heading })).toBeVisible();

    await page.reload(); // a client route reloads to the app, and the Session survives
    await expect(page.getByRole('heading', { name: role.heading })).toBeVisible();

    await page.getByRole('button', { name: 'تسجيل الخروج' }).click();
    await expect(page.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible();
    await page.goto(role.path);
    await expect(page.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible();
  });
}

test('a wrong password shows the server message', async ({ page }) => {
  await signIn(page, { username: ADMIN.username, password: 'wrong-password' });
  await expect(page.getByRole('alert')).toHaveText('اسم المستخدم أو كلمة المرور غير صحيحة');
});

test('logging out ends only this device Session', async ({ browser }) => {
  const a = await (await browser.newContext()).newPage();
  const b = await (await browser.newContext()).newPage();
  await signIn(a, ADMIN);
  await signIn(b, ADMIN);
  await expect(b.getByRole('heading', { name: 'دخول' })).toBeVisible();
  await a.getByRole('button', { name: 'تسجيل الخروج' }).click();
  await expect(a.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible();
  await b.reload();
  await expect(b.getByRole('heading', { name: 'دخول' })).toBeVisible();
});

test('an unknown API path is a JSON 404 and a client route is the app', async ({ request }) => {
  const missing = await request.get('/api/nope');
  expect(missing.status()).toBe(404);
  expect(((await missing.json()) as { code: string }).code).toBe('not_found');
  const route = await request.get('/exits/5');
  expect(route.status()).toBe(200);
  expect(await route.text()).toContain('<div id="root">');
});
