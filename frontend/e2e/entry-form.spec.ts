import { expect, test, type Page } from '@playwright/test';
import { CLERK } from './env.ts';

const WIDTHS = [375, 768, 1024, 1366] as const;

async function openForm(page: Page, width: number) {
  await page.setViewportSize({ width, height: 800 });
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(CLERK.username);
  await page.getByLabel('كلمة المرور').fill(CLERK.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'دخول', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'إضافة دخول' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.waitForLoadState('networkidle');
}

async function choose(page: Page, label: string) {
  await page.getByRole('dialog').getByRole('combobox', { name: new RegExp(label) }).click();
  await page.getByRole('option').first().click();
}

for (const width of WIDTHS) {
  test(`form at ${width}px: fits, targets >= 44px, ${width < 768 ? 'full screen with a fixed save bar' : 'drawer from the right'}`, async ({ page }, info) => {
    await openForm(page, width);
    const dialog = page.getByRole('dialog');
    const box = await dialog.boundingBox();
    if (!box) throw new Error('no dialog box');
    if (width < 768) {
      expect(Math.round(box.width)).toBe(width);
      expect(Math.round(box.height)).toBe(800);
      const save = await page.getByRole('button', { name: 'حفظ', exact: true }).boundingBox();
      expect(Math.round((save?.y ?? 0) + (save?.height ?? 0))).toBeGreaterThan(800 - 24); // at the bottom edge
    } else {
      expect(Math.round(box.x + box.width)).toBe(width); // flush with the right edge
      expect(box.width).toBeLessThan(width);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    const small = await dialog.locator('button, input, textarea').evaluateAll((els) => els
      .filter((el) => { const b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0; })
      .map((el) => ({ n: `${el.tagName}|${el.getAttribute('aria-label') ?? el.getAttribute('name') ?? ''}`, h: el.getBoundingClientRect().height }))
      .filter((x) => x.h < 44));
    expect(small).toEqual([]);
    await page.screenshot({ path: info.outputPath(`entry-form-${width}.png`) });
    await info.attach(`entry-form-${width}`, { path: info.outputPath(`entry-form-${width}.png`), contentType: 'image/png' });
  });
}

test('a clerk records two Entries in a row; chamber and type are prefilled the second time', async ({ page }) => {
  await openForm(page, 375);
  const dialog = page.getByRole('dialog');
  await choose(page, 'البائع');
  await choose(page, 'النوع');
  await dialog.getByLabel(/العنبر/).fill('٤');
  await dialog.getByLabel(/الوزن/).fill('١٢٫٥');
  await dialog.getByLabel(/الأكياس/).fill('3');
  await dialog.getByRole('button', { name: 'حفظ', exact: true }).click();
  await expect(dialog.getByText('تم الحفظ')).toBeVisible();
  await expect(dialog.getByLabel(/العنبر/)).toHaveValue('٤');
  await expect(dialog.getByLabel(/الوزن/)).toHaveValue('');
  await choose(page, 'البائع');
  await dialog.getByLabel(/الوزن/).fill('7');
  await dialog.getByLabel(/الأكياس/).fill('1');
  await dialog.getByRole('button', { name: 'حفظ', exact: true }).click();
  await expect(dialog.getByText('تم الحفظ')).toBeVisible();
});

test('the date picker is Arabic and its week starts on Saturday', async ({ page }) => {
  await openForm(page, 1366);
  await page.getByRole('dialog').getByLabel(/التاريخ/).click();
  const headers = await page.locator('.mantine-DatePicker-weekday, .mantine-DateInput-weekday, [class*=weekday]').allInnerTexts();
  expect(headers.length).toBeGreaterThanOrEqual(7);
  expect(headers[0]).toMatch(/^س/); // السبت
});
