import { expect, test, type Browser, type Page } from '@playwright/test';
import { ACCOUNTANT, CLERK } from './env.ts';

const WIDTHS = [375, 768, 1024, 1366] as const;

async function signIn(page: Page, user: { username: string; password: string }) {
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(user.username);
  await page.getByLabel('كلمة المرور').fill(user.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page).toHaveURL(/\/(entries|review-queue)$/);
}

/** The clerk records one Exit through the form (no price). */
async function clerkAddsExit(browser: Browser, width: number) {
  const context = await browser.newContext({ locale: 'ar-EG', viewport: { width, height: 800 } });
  const page = await context.newPage();
  const seen: string[] = [];
  page.on('request', (r) => { seen.push(new URL(r.url()).pathname); });
  await signIn(page, CLERK);
  await page.goto('/exits');
  await page.getByRole('button', { name: 'إضافة خروج' }).click();
  const dialog = page.getByRole('dialog');
  for (const [label, name] of [['المشتري', 'مشتري أ'], ['البائع', 'بائع أ'], ['النوع', 'سبونتا']] as const) {
    await dialog.getByRole('combobox', { name: new RegExp(label) }).click();
    await page.getByRole('option', { name, exact: true }).click();
  }
  await dialog.getByLabel(/العنبر/).fill('1');
  await dialog.getByLabel(/الوزن/).fill('1');
  await dialog.getByLabel(/الأكياس/).fill('1');
  await dialog.getByRole('button', { name: 'حفظ', exact: true }).click();
  await expect(dialog.getByText('تم الحفظ')).toBeVisible();
  return { context, seen, page };
}

const badgeCount = async (page: Page) => {
  const badge = page.getByTestId('review-badge').filter({ visible: true }).first();
  if (!(await badge.count())) return 0;
  const text = (await badge.locator('[aria-hidden]').innerText()).replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)));
  return Number(text);
};

test('a clerk adds an Exit, the Accountant prices it in the Review queue and the badge goes down', async ({ page, browser }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  await signIn(page, ACCOUNTANT);
  await page.goto('/review-queue');
  await page.getByRole('heading', { name: 'قائمة المراجعة' }).waitFor();
  await page.waitForLoadState('networkidle');
  const before = await badgeCount(page);

  const clerk = await clerkAddsExit(browser, 375);
  await clerk.context.close();

  // The open page picks the new Exit up without a reload: a window focus refreshes the badge.
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect.poll(() => badgeCount(page)).toBe(before + 1);

  await page.reload();
  const cards = page.getByRole('list', { name: 'عمليات الخروج بانتظار المراجعة' }).locator(':scope > li');
  const card = cards.filter({ has: page.getByRole('button', { name: 'تسعير' }) }).first();
  await card.getByLabel(/سعر الكيلو/).fill('٣٫٢٥');
  await expect(card.getByText('الإجمالي: ٣٫٢٥ جنيه')).toBeVisible();
  const remaining = await cards.count();
  await card.getByRole('button', { name: 'تسعير' }).click();
  await expect(page.getByText('تم التسعير')).toBeVisible();
  await expect(cards).toHaveCount(remaining - 1);
  await expect.poll(() => badgeCount(page)).toBe(before);
});

test('a clerk never sees the Review queue, its badge or any request for it', async ({ page, browser }) => {
  // make sure something waits, so a leak would show
  const other = await clerkAddsExit(browser, 375);
  await other.context.close();
  const seen: string[] = [];
  page.on('request', (r) => { seen.push(new URL(r.url()).pathname); });
  await page.setViewportSize({ width: 1366, height: 800 });
  await signIn(page, CLERK);
  await page.goto('/review-queue');
  await expect(page).toHaveURL(/\/entries$/);
  await page.goto('/exits');
  await page.locator('.rt-table, .rt-cards').first().waitFor();
  await page.waitForLoadState('networkidle');
  expect(await page.getByTestId('review-badge').count()).toBe(0);
  expect(await page.getByRole('link', { name: /المراجعة/ }).count()).toBe(0);
  expect(await page.locator('body').innerText()).not.toMatch(/قائمة المراجعة|سعر|الإجمالي|جنيه|المخزون/);
  expect(seen.filter((p) => p.startsWith('/api/review-queue'))).toEqual([]);
});

for (const width of WIDTHS) {
  test(`Review queue at ${width}px: fits, targets >= 44px`, async ({ page, browser }, info) => {
    const other = await clerkAddsExit(browser, width);
    await other.context.close();
    await page.setViewportSize({ width, height: 800 });
    await signIn(page, ACCOUNTANT);
    await page.goto('/review-queue');
    await page.locator('.rt-table, .rt-cards').first().waitFor();
    await page.waitForLoadState('networkidle');
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    const small = await page.locator('main').locator('button, input').evaluateAll((els) => els
      .filter((el) => { const b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0; })
      .map((el) => ({ n: `${el.tagName}|${el.textContent}|${el.getAttribute('aria-label') ?? ''}`, h: el.getBoundingClientRect().height }))
      .filter((x) => x.h < 44));
    expect(small).toEqual([]);
    await page.screenshot({ path: info.outputPath(`review-queue-${width}.png`) });
    await info.attach(`review-queue-${width}`, { path: info.outputPath(`review-queue-${width}.png`), contentType: 'image/png' });
  });
}
