import { expect, test, type Page } from '@playwright/test';
import { CLERK } from './env.ts';

async function openEntries(page: Page, width: number, path = '/entries') {
  await page.setViewportSize({ width, height: 800 });
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(CLERK.username);
  await page.getByLabel('كلمة المرور').fill(CLERK.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'دخول', exact: true })).toBeVisible();
  await page.goto(path);
}

test('phone: one card per Entry, Arabic digits', async ({ page }) => {
  await openEntries(page, 375);
  const cards = page.getByRole('listitem');
  await expect(cards.first()).toBeVisible();
  expect(await cards.count()).toBeLessThanOrEqual(50);
  expect(await cards.first().innerText()).toMatch(/[٠-٩]{2}\/[٠-٩]{2}\/[٠-٩]{4}/);
  expect(await cards.first().innerText()).not.toMatch(/[0-9]/);
});

test('tablet: the table scrolls inside its box and the first column is fixed', async ({ page }) => {
  await openEntries(page, 768);
  const box = page.locator('.rt-scroll');
  await expect(box).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  expect(await page.locator('.rt-table tbody td:first-child').first().evaluate((el) => getComputedStyle(el).position)).toBe('sticky');
  expect(await page.locator('.rt-table thead th').first().evaluate((el) => getComputedStyle(el).position)).toBe('sticky');
  const numeric = page.locator('.rt-table tbody td.rt-numeric').first();
  expect(await numeric.evaluate((el) => getComputedStyle(el).textAlign)).toBe('end');
});

test('page and filters live in the address and the back button restores them', async ({ page }) => {
  // The fixture has fewer than 50 Entries: tell the page there are 120 so paging has somewhere to go.
  await page.route('**/api/entries?*', async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { total: number };
    await route.fulfill({ response, json: { ...body, total: 120 } });
  });
  await openEntries(page, 1366);
  await expect(page.locator('.rt-table tbody tr').first()).toBeVisible();
  await page.getByRole('button', { name: 'التالي' }).click();
  await expect(page).toHaveURL(/page=2/);
  await page.getByLabel('من تاريخ').fill('2000-01-01');
  await expect(page).toHaveURL(/date_from=2000-01-01/);
  await page.goBack();
  await expect(page).not.toHaveURL(/date_from/);
  await expect(page).toHaveURL(/page=2/);
  await page.goBack();
  await expect(page).not.toHaveURL(/page=/);
});

test('phone: filters open from a «تصفية» button', async ({ page }) => {
  await openEntries(page, 375);
  await page.getByRole('button', { name: 'تصفية' }).click();
  await page.getByLabel('العنبر').fill('٣');
  await page.getByRole('button', { name: 'تطبيق' }).click();
  await expect(page).toHaveURL(/chamber_number=3/);
});
