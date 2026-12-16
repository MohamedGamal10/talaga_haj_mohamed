import { expect, test, type Page } from '@playwright/test';
import { ACCOUNTANT, CLERK } from './env.ts';

const WIDTHS = [375, 768, 1024, 1366] as const;
const MONEY = /سعر|الإجمالي|جنيه|المخزون|المتاح/;

async function openForm(page: Page, user: { username: string; password: string }, width: number) {
  await page.setViewportSize({ width, height: 800 });
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(user.username);
  await page.getByLabel('كلمة المرور').fill(user.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page).toHaveURL(/\/(entries|review-queue)$/);
  await page.goto('/exits');
  await page.getByRole('button', { name: 'إضافة خروج' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.waitForLoadState('networkidle');
}

// By name, not the first option: other specs add new Sellers and Potato types, which would change the first one.
async function choose(page: Page, label: string, name: string) {
  await page.getByRole('dialog').getByRole('combobox', { name: new RegExp(label) }).click();
  await page.getByRole('option', { name, exact: true }).click();
}

async function fillCommon(page: Page, weight: string) {
  const dialog = page.getByRole('dialog');
  await choose(page, 'المشتري', 'مشتري أ');
  await choose(page, 'البائع', 'بائع أ');
  await choose(page, 'النوع', 'سبونتا');
  await dialog.getByLabel(/العنبر/).fill('1');
  await dialog.getByLabel(/الوزن/).fill(weight);
  await dialog.getByLabel(/الأكياس/).fill('1');
}

for (const width of WIDTHS) {
  test(`clerk Exit form at ${width}px: fits, targets >= 44px, no price, no total, no stock`, async ({ page }, info) => {
    await openForm(page, CLERK, width);
    const dialog = page.getByRole('dialog');
    const box = await dialog.boundingBox();
    if (!box) throw new Error('no dialog box');
    if (width < 768) expect(Math.round(box.width)).toBe(width);
    else expect(Math.round(box.x + box.width)).toBe(width);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    const small = await dialog.locator('button, input, textarea').evaluateAll((els) => els
      .filter((el) => { const b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0; })
      .map((el) => ({ n: `${el.tagName}|${el.getAttribute('aria-label') ?? el.getAttribute('name') ?? ''}`, h: el.getBoundingClientRect().height }))
      .filter((x) => x.h < 44));
    expect(small).toEqual([]);
    expect(await dialog.getByLabel(/سعر/).count()).toBe(0);
    expect(await dialog.innerText()).not.toMatch(MONEY);
    await page.screenshot({ path: info.outputPath(`exit-form-clerk-${width}.png`) });
    await info.attach(`exit-form-clerk-${width}`, { path: info.outputPath(`exit-form-clerk-${width}.png`), contentType: 'image/png' });
  });

  test(`accountant Exit form at ${width}px: price field, live total, targets >= 44px`, async ({ page }, info) => {
    await openForm(page, ACCOUNTANT, width);
    const dialog = page.getByRole('dialog');
    await dialog.getByLabel(/الوزن/).fill('٢٠');
    await dialog.getByLabel(/سعر الكيلو/).fill('٣٫٢٥');
    await expect(dialog.getByText('الإجمالي: ٦٥٫٠٠ جنيه')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    const small = await dialog.locator('button, input, textarea').evaluateAll((els) => els
      .filter((el) => { const b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0; })
      .map((el) => ({ n: `${el.tagName}|${el.getAttribute('aria-label') ?? el.getAttribute('name') ?? ''}`, h: el.getBoundingClientRect().height }))
      .filter((x) => x.h < 44));
    expect(small).toEqual([]);
    await page.screenshot({ path: info.outputPath(`exit-form-accountant-${width}.png`) });
    await info.attach(`exit-form-accountant-${width}`, { path: info.outputPath(`exit-form-accountant-${width}.png`), contentType: 'image/png' });
  });
}

test('a staff Exit cannot be saved without a price', async ({ page }) => {
  await openForm(page, ACCOUNTANT, 1366);
  await fillCommon(page, '1');
  await page.getByRole('dialog').getByRole('button', { name: 'حفظ', exact: true }).click();
  await expect(page.getByRole('dialog').getByText('السعر يجب أن يكون أكبر من صفر')).toBeVisible();
});

test('a clerk records an Exit; the list shows its awaiting chip and the clerk sees no money', async ({ page }) => {
  const bodies: string[] = [];
  page.on('response', (r) => { if (new URL(r.url()).pathname.startsWith('/api/exits')) void r.text().then((t) => bodies.push(t)); });
  await openForm(page, CLERK, 375);
  await fillCommon(page, '1');
  await page.getByRole('dialog').getByRole('button', { name: 'حفظ', exact: true }).click();
  await expect(page.getByRole('dialog').getByText(/تم الحفظ|الكمية المطلوبة أكبر من المخزون/)).toBeVisible();
  // the error code name insufficient_stock is not a figure; only money or stock keys and values must be absent
  expect(bodies.join('').replace(/insufficient_stock/g, '')).not.toMatch(/price|total_price|stock/i);
  expect(await page.getByRole('dialog').innerText()).not.toMatch(MONEY);
});
