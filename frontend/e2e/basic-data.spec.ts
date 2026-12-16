import { expect, test, type Page } from '@playwright/test';
import { ACCOUNTANT, CLERK } from './env.ts';

const WIDTHS = [375, 768, 1024, 1366] as const;

async function signIn(page: Page, user: { username: string; password: string }, width: number, path = '/basic-data') {
  await page.setViewportSize({ width, height: 800 });
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(user.username);
  await page.getByLabel('كلمة المرور').fill(user.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page).toHaveURL(/\/(entries|review-queue)$/);
  await page.goto(path);
}

const overflow = (page: Page) => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

for (const width of WIDTHS) {
  test(`basic data at ${width}px: tabs, a new Seller is added, renamed and deleted; targets are 44 px`, async ({ page }, info) => {
    await signIn(page, ACCOUNTANT, width);
    await expect(page.getByRole('heading', { level: 1, name: 'البيانات الأساسية' })).toBeVisible();
    await page.locator('.rt-table, .rt-cards').first().waitFor();
    for (const name of ['البائعين', 'المشترين', 'الأنواع']) {
      const tab = page.getByRole('tab', { name });
      await tab.click();
      expect((await tab.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(44);
    }
    await page.getByRole('tab', { name: 'البائعين' }).click();
    const added = `بائع أساسي ${String(width)}`;
    await page.getByRole('button', { name: 'إضافة بائع' }).click();
    const dialog = page.getByRole('dialog');
    await dialog.getByLabel(/الاسم/).fill(added);
    await dialog.getByLabel('رقم الهاتف').fill('01012345678');
    await page.screenshot({ path: info.outputPath(`form-${String(width)}.png`) });
    await info.attach(`form-${String(width)}`, { path: info.outputPath(`form-${String(width)}.png`), contentType: 'image/png' });
    await dialog.getByRole('button', { name: 'حفظ' }).click();
    await expect(dialog).toBeHidden();
    await page.getByLabel('بحث في البائعين').fill(added);
    await expect(page.getByText(added).first()).toBeVisible();
    await expect(page.getByText('٠١٠١٢٣٤٥٦٧٨').first()).toBeVisible();
    expect(await overflow(page)).toBeLessThanOrEqual(0);
    await page.screenshot({ path: info.outputPath(`list-${String(width)}.png`), fullPage: true });
    await info.attach(`list-${String(width)}`, { path: info.outputPath(`list-${String(width)}.png`), contentType: 'image/png' });

    await page.getByRole('button', { name: 'خيارات' }).first().click();
    await page.getByRole('menuitem', { name: 'تعديل' }).click();
    await dialog.getByLabel(/الاسم/).fill(`${added} معدل`);
    await dialog.getByRole('button', { name: 'حفظ' }).click();
    await expect(dialog).toBeHidden();
    await page.getByLabel('بحث في البائعين').fill(`${added} معدل`);
    await expect(page.getByText(`${added} معدل`).first()).toBeVisible();

    await page.getByRole('button', { name: 'خيارات' }).first().click();
    await page.getByRole('menuitem', { name: 'حذف' }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'حذف' }).click();
    await expect(page.getByRole('dialog')).toBeHidden();
    await expect(page.getByText(`${added} معدل`)).toHaveCount(0);
  });
}

test('a used Potato type cannot be deleted: the server message shows and the type stays', async ({ page }, info) => {
  await signIn(page, ACCOUNTANT, 375, '/basic-data?tab=potato_type');
  await page.locator('.rt-cards, .rt-table').first().waitFor();
  const used = page.getByRole('listitem').filter({ hasText: 'سبونتا' }).first();
  await used.getByRole('button', { name: 'خيارات' }).click();
  await page.getByRole('menuitem', { name: 'حذف' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'حذف' }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'لا يمكن حذف النوع لأنه مستخدم' })).toBeVisible();
  await page.screenshot({ path: info.outputPath('in-use-375.png') });
  await info.attach('in-use-375', { path: info.outputPath('in-use-375.png'), contentType: 'image/png' });
});

test('a clerk has no menu item and is sent away from the page', async ({ page }) => {
  await signIn(page, CLERK, 1366, '/basic-data');
  await expect(page).toHaveURL(/\/entries$/);
  await expect(page.getByRole('link', { name: 'البيانات الأساسية' })).toHaveCount(0);
});
