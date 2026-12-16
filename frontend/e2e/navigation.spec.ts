import { expect, test, type Page } from '@playwright/test';
import { ACCOUNTANT, ADMIN, CLERK } from './env.ts';

const ROLES = [
  { name: 'admin', user: ADMIN, side: ['دخول', 'خروج', 'المراجعة', 'البيانات الأساسية', 'المستخدمون', 'تغيير كلمة المرور'], tabs: ['دخول', 'خروج', 'المراجعة', 'المزيد'] },
  { name: 'accountant', user: ACCOUNTANT, side: ['دخول', 'خروج', 'المراجعة', 'البيانات الأساسية', 'تغيير كلمة المرور'], tabs: ['دخول', 'خروج', 'المراجعة', 'المزيد'] },
  { name: 'clerk', user: CLERK, side: ['دخول', 'خروج', 'تغيير كلمة المرور'], tabs: ['دخول', 'خروج', 'المزيد'] },
] as const;

async function signIn(page: Page, user: { username: string; password: string }) {
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(user.username);
  await page.getByLabel('كلمة المرور').fill(user.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page).toHaveURL(/\/(entries|review-queue)$/);
}

async function texts(page: Page, nav: string) {
  const menu = page.getByRole('navigation', { name: nav });
  await expect(menu).toBeVisible();
  // The review badge (a count that depends on the data) is not part of the item's name.
  return (await menu.getByRole('link').evaluateAll((links) => links.map((a) => [...a.childNodes]
    .filter((n) => !(n instanceof Element && n.classList.contains('review-badge')))
    .map((n) => n.textContent ?? '').join('').trim())));
}

for (const role of ROLES) {
  test(`${role.name}: phone 375 shows the tab bar and no side menu`, async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 800 });
    await signIn(page, role.user);
    expect(await texts(page, 'التبويبات')).toEqual(role.tabs);
    await expect(page.getByRole('navigation', { name: 'القائمة الرئيسية' })).toBeHidden();
    await page.getByRole('navigation', { name: 'التبويبات' }).getByRole('link', { name: 'المزيد' }).click();
    await expect(page.getByRole('region', { name: 'المزيد' }).getByRole('button', { name: 'تسجيل الخروج' })).toBeVisible();
  });

  test(`${role.name}: tablet 768 and 1024 collapse the side menu behind the burger`, async ({ page }) => {
    for (const width of [768, 1024]) {
      await page.setViewportSize({ width, height: 800 });
      await signIn(page, role.user);
      await expect(page.getByRole('navigation', { name: 'التبويبات' })).toBeHidden();
      await expect(page.getByRole('navigation', { name: 'القائمة الرئيسية' })).toBeHidden();
      await page.getByRole('button', { name: 'القائمة' }).click();
      expect(await texts(page, 'القائمة الرئيسية')).toEqual(role.side);
      await page.getByRole('button', { name: 'القائمة' }).click();
      await expect(page.getByRole('navigation', { name: 'القائمة الرئيسية' })).toBeHidden();
      await page.getByRole('button', { name: 'القائمة' }).click();
      await page.getByRole('button', { name: 'تسجيل الخروج' }).click();
      await expect(page.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible();
    }
  });

  test(`${role.name}: laptop 1200 and 1366 show the fixed side menu on the right`, async ({ page }) => {
    for (const width of [1200, 1366]) {
      await page.setViewportSize({ width, height: 800 });
      await signIn(page, role.user);
      await expect(page.getByRole('button', { name: 'القائمة' })).toBeHidden();
      await expect(page.getByRole('navigation', { name: 'التبويبات' })).toBeHidden();
      expect(await texts(page, 'القائمة الرئيسية')).toEqual(role.side);
      const box = await page.getByRole('navigation', { name: 'القائمة الرئيسية' }).boundingBox();
      expect((box?.x ?? 0) + (box?.width ?? 0)).toBeGreaterThan(width - 2); // flush with the right edge
      await page.getByRole('button', { name: 'تسجيل الخروج' }).click();
      await expect(page.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible();
    }
  });
}

test('the manifest and its icons are served, and there is no service worker', async ({ page, request }) => {
  const res = await request.get('/manifest.webmanifest');
  expect(res.ok()).toBe(true);
  expect(res.headers()['content-type']).toContain('application/manifest+json');
  const manifest = await res.json() as { name: string; icons: { src: string }[] };
  expect(manifest.name).toBe('ثلاجة الحاج محمد حميدة');
  for (const icon of manifest.icons) expect((await request.get(icon.src)).ok(), icon.src).toBe(true);
  await page.goto('/sign-in');
  await expect(page.locator('link[rel=manifest]')).toHaveAttribute('href', '/manifest.webmanifest');
  expect(await page.evaluate(async () => (await navigator.serviceWorker.getRegistrations()).length)).toBe(0);
});
