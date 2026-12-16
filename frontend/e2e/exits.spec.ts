import { expect, test, type Page } from '@playwright/test';
import { ACCOUNTANT, CLERK } from './env.ts';

async function openExits(page: Page, user: { username: string; password: string }, width: number) {
  const bodies: string[] = [];
  page.on('response', (r) => {
    if (new URL(r.url()).pathname === '/api/exits') void r.text().then((t) => bodies.push(t));
  });
  await page.setViewportSize({ width, height: 800 });
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(user.username);
  await page.getByLabel('كلمة المرور').fill(user.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page).toHaveURL(/\/(entries|review-queue)$/);
  await page.goto('/exits');
  await page.locator('.rt-table, .rt-cards').first().waitFor();
  return bodies;
}

for (const width of [375, 768, 1024, 1366]) {
  test(`clerk at ${width}px: the API sends no money and the screen shows none`, async ({ page }) => {
    const bodies = await openExits(page, CLERK, width);
    await expect.poll(() => bodies.length).toBeGreaterThan(0);
    expect(bodies.join('')).not.toMatch(/price|total_price|stock/i);
    const text = await page.locator('main, body').first().innerText();
    expect(text).not.toMatch(/سعر|الإجمالي|جنيه|المخزون/);
    expect(text).not.toMatch(/[0-9]/);
  });
}

test('accountant sees price per kg and total columns on a laptop', async ({ page }) => {
  const bodies = await openExits(page, ACCOUNTANT, 1366);
  await expect.poll(() => bodies.length).toBeGreaterThan(0);
  expect(bodies.join('')).toContain('price_per_unit');
  const heads = await page.locator('.rt-table thead th').allInnerTexts();
  expect(heads).toContain('سعر الكيلو (جنيه)');
  expect(heads).toContain('الإجمالي (جنيه)');
});
