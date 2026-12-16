import { expect, test, type Page } from '@playwright/test';
import { ACCOUNTANT, ADMIN } from './env.ts';

const WIDTHS = [375, 768, 1024, 1366] as const;

async function signIn(page: Page, user: { username: string; password: string }) {
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(user.username);
  await page.getByLabel('كلمة المرور').fill(user.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
}

async function openUsers(page: Page, width: number) {
  await page.setViewportSize({ width, height: 800 });
  await signIn(page, ADMIN);
  await expect(page).toHaveURL(/\/(entries|review-queue)$/);
  await page.goto('/users');
  await page.locator('.rt-table, .rt-cards').first().waitFor();
}

/** Opens the ⋮ menu of a row and taps one item (closed menus of other rows stay in the page). */
async function pick(page: Page, row: ReturnType<typeof rowOf>, item: string) {
  const button = row.getByRole('button', { name: 'خيارات' });
  await button.click();
  const menu = page.locator(`[id="${(await button.getAttribute('aria-controls')) ?? ''}"]`);
  await menu.getByRole('menuitem', { name: item }).click();
}

const rowOf = (page: Page, name: string) => page.locator('.rt-cards li, .rt-table tbody tr').filter({ hasText: name });

for (const width of WIDTHS) {
  test(`users form at ${width}px fits and has 44px targets`, async ({ page }, info) => {
    await openUsers(page, width);
    await page.getByRole('button', { name: 'إضافة مستخدم' }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await page.waitForLoadState('networkidle');
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    const small = await dialog.locator('button, input, textarea').evaluateAll((els) => els
      .filter((el) => { const b = el.getBoundingClientRect(); return b.width > 0 && b.height > 0; })
      .map((el) => ({ n: `${el.tagName}|${el.getAttribute('aria-label') ?? el.getAttribute('name') ?? ''}`, h: el.getBoundingClientRect().height }))
      .filter((x) => x.h < 44));
    expect(small).toEqual([]);
    await page.screenshot({ path: info.outputPath(`users-form-${width}.png`) });
    await info.attach(`users-form-${width}`, { path: info.outputPath(`users-form-${width}.png`), contentType: 'image/png' });
  });
}

test('an Admin creates a clerk who must change the password, then deactivates and reactivates; yourself is refused', async ({ page, browser }) => {
  const username = `e2e-made-${String(Date.now())}`;
  const temp = 'temporary-pass-1';
  await openUsers(page, 1366);
  await page.getByRole('button', { name: 'إضافة مستخدم' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('الاسم', { exact: false }).first().fill('موظف مضاف');
  await dialog.getByLabel('اسم المستخدم').fill(username);
  await dialog.getByRole('combobox', { name: /الدور/ }).click();
  await page.getByRole('option', { name: 'مدخل بيانات' }).click();
  await dialog.getByLabel(/كلمة مرور مؤقتة/).fill(temp);
  await dialog.getByRole('button', { name: 'حفظ', exact: true }).click();
  await expect(dialog).toBeHidden();
  await expect(rowOf(page, username)).toBeVisible();

  // The new clerk is sent to the forced password change.
  const other = await (await browser.newContext()).newPage();
  await signIn(other, { username, password: temp });
  await expect(other.getByRole('heading', { name: 'تغيير كلمة المرور' })).toBeVisible();
  await other.context().close();

  // Deactivate, see the chip, then reactivate.
  await pick(page, rowOf(page, username), 'إيقاف');
  await page.getByRole('dialog').getByRole('button', { name: 'إيقاف', exact: true }).click();
  await expect(rowOf(page, username).getByText('موقوف')).toBeVisible();
  await pick(page, rowOf(page, username), 'إعادة التفعيل');
  await expect(rowOf(page, username).getByText('موقوف')).toBeHidden();

  // Deactivating yourself is refused with the server's message.
  await pick(page, rowOf(page, ADMIN.username), 'إيقاف');
  await page.getByRole('dialog').getByRole('button', { name: 'إيقاف', exact: true }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'لا يمكنك إيقاف حسابك بنفسك' })).toBeVisible();
});

test('an Accountant has no users link and is sent away from /users', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 800 });
  await signIn(page, ACCOUNTANT);
  await expect(page).toHaveURL(/\/review-queue$/);
  await expect(page.getByRole('navigation', { name: 'القائمة الرئيسية' }).getByRole('link', { name: 'المستخدمون' })).toHaveCount(0);
  await page.goto('/users');
  await expect(page.getByRole('heading', { level: 1, name: 'المستخدمون' })).toHaveCount(0);
  await expect(page).toHaveURL(/\/review-queue$/);
});
