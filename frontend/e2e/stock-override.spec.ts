import { expect, test, type Page } from '@playwright/test';
import { ACCOUNTANT, ADMIN, CLERK } from './env.ts';

const WIDTHS = [375, 768, 1024, 1366] as const;
const MESSAGE = 'الكمية المطلوبة أكبر من المخزون المتاح';

async function signIn(page: Page, user: { username: string; password: string }, width: number) {
  await page.setViewportSize({ width, height: 800 });
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(user.username);
  await page.getByLabel('كلمة المرور').fill(user.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page).toHaveURL(/\/(entries|review-queue)$/);
}

/** As the signed-in Admin: put `weight` kg / `sacks` sacks of the first Seller's first-named type into an empty Chamber. */
async function seedStock(page: Page, chamber: number, weight: number, sacks: number) {
  const { csrf_token: csrf } = (await (await page.request.get('/api/auth/csrf')).json()) as { csrf_token: string };
  const ids = async (path: string, name: string) => {
    const body = (await (await page.request.get(path)).json()) as { items: { id: number; name: string }[] };
    return body.items.find((i) => i.name === name)?.id ?? 0;
  };
  const response = await page.request.post('/api/entries', {
    headers: { 'X-CSRF-Token': csrf },
    data: { seller_id: await ids('/api/sellers', 'بائع أ'), potato_type_id: await ids('/api/potato-types', 'سبونتا'),
      chamber_number: chamber, weight, sacks_count: sacks, date: '2026-03-01' },
  });
  expect(response.ok()).toBeTruthy();
}

async function choose(page: Page, label: string, name: string) {
  await page.getByRole('dialog').getByRole('combobox', { name: new RegExp(label) }).click();
  await page.getByRole('option', { name, exact: true }).click();
}

async function fillExit(page: Page, chamber: number, weight: string, price?: string) {
  await page.goto('/exits');
  await page.getByRole('button', { name: 'إضافة خروج' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await page.waitForLoadState('networkidle');
  await choose(page, 'المشتري', 'مشتري أ');
  await choose(page, 'البائع', 'بائع أ');
  await choose(page, 'النوع', 'سبونتا');
  await dialog.getByLabel(/العنبر/).fill(String(chamber));
  await dialog.getByLabel(/الوزن/).fill(weight);
  await dialog.getByLabel(/الأكياس/).fill('3');
  if (price) await dialog.getByLabel(/سعر الكيلو/).fill(price);
  return dialog;
}

const smallTargets = (page: Page) => page.getByRole('dialog', { name: 'تجاوز المخزون' }).locator('button').evaluateAll((els) => els
  .filter((el) => { const b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0; })
  .map((el) => ({ n: el.textContent, h: el.getBoundingClientRect().height })).filter((x) => x.h < 44));

WIDTHS.forEach((width, index) => {
  test(`Admin override dialog at ${width}px: figures, fits, targets >= 44px, override saves`, async ({ page }, info) => {
    const chamber = 70 + index;
    await signIn(page, ADMIN, width);
    await seedStock(page, chamber, 10, 5);
    const dialog = await fillExit(page, chamber, '25', '٤');
    await dialog.getByRole('button', { name: 'حفظ', exact: true }).click();
    const override = page.getByRole('dialog', { name: 'تجاوز المخزون' });
    await expect(override).toBeVisible();
    await expect(override.getByText(MESSAGE)).toBeVisible();
    await expect(override.getByText('الوزن المتاح').locator('xpath=following-sibling::dd')).toHaveText('١٠ كجم');
    await expect(override.getByText('الأكياس المتاحة').locator('xpath=following-sibling::dd')).toHaveText('٥');
    await expect(override.getByText('الوزن المراد حفظه').locator('xpath=following-sibling::dd')).toHaveText('٢٥ كجم');
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    expect(await smallTargets(page)).toEqual([]);
    const box = await override.boundingBox();
    if (!box) throw new Error('no dialog box');
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width).toBeLessThanOrEqual(width);
    await page.screenshot({ path: info.outputPath(`stock-override-${width}.png`) });
    await info.attach(`stock-override-${width}`, { path: info.outputPath(`stock-override-${width}.png`), contentType: 'image/png' });

    await override.getByRole('button', { name: 'حفظ مع تجاوز المخزون' }).click();
    await expect(page.getByText('تم الحفظ')).toBeVisible();
    await expect(override).toBeHidden();
  });
});

test('Accountant sees the figures under the weight field; no override', async ({ page }) => {
  await signIn(page, ADMIN, 1366);
  await seedStock(page, 80, 10, 5);
  await page.context().clearCookies();
  await signIn(page, ACCOUNTANT, 1366);
  const dialog = await fillExit(page, 80, '25', '4');
  await dialog.getByRole('button', { name: 'حفظ', exact: true }).click();
  await expect(dialog.getByText(`${MESSAGE}. المتاح: ١٠ كجم و ٥ أكياس`)).toBeVisible();
  await expect(page.getByText('حفظ مع تجاوز المخزون')).toHaveCount(0);
});

test('a clerk gets only the message: no figure in the API body or on the screen', async ({ page }) => {
  await signIn(page, ADMIN, 375);
  await seedStock(page, 81, 10, 5);
  await page.context().clearCookies();
  await signIn(page, CLERK, 375);
  const bodies: string[] = [];
  page.on('response', (r) => { if (r.request().method() === 'POST' && new URL(r.url()).pathname === '/api/exits') void r.text().then((t) => bodies.push(t)); });
  const dialog = await fillExit(page, 81, '25');
  await dialog.getByRole('button', { name: 'حفظ', exact: true }).click();
  await expect(dialog.getByText(MESSAGE)).toBeVisible();
  await expect(page.getByText('حفظ مع تجاوز المخزون')).toHaveCount(0);
  expect(bodies).toHaveLength(1);
  expect(bodies[0]).toContain('insufficient_stock');
  expect(bodies[0]).not.toMatch(/available|"weight"|sacks/);
  expect(bodies[0]).not.toMatch(/\d/);
  expect(await dialog.innerText()).not.toMatch(/المتاح:|١٠ كجم|[٠-٩]+ أكياس/);
});
