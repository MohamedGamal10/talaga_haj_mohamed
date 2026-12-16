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

for (const width of WIDTHS) {
  test(`add from the form at ${width}px: the add option fits and has a 44 px target; a new Seller stays selected`, async ({ page }, info) => {
    await openForm(page, width);
    const dialog = page.getByRole('dialog');
    const name = `بائع جديد ${String(width)}`;
    await dialog.getByRole('combobox', { name: /البائع/ }).fill(name);
    const option = page.getByRole('option', { name: `إضافة "${name}" جديد` });
    await expect(option).toBeVisible();
    expect((await option.boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(44);
    await page.screenshot({ path: info.outputPath(`add-option-${String(width)}.png`) });
    await info.attach(`add-option-${String(width)}`, { path: info.outputPath(`add-option-${String(width)}.png`), contentType: 'image/png' });
    await option.click();
    await expect(dialog.getByRole('combobox', { name: /البائع/ })).toHaveValue(name);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
  });
}

test('a duplicate Seller name asks first: «لا» adds nothing, «نعم» adds and selects (fits at 375 px)', async ({ page }, info) => {
  await openForm(page, 375);
  const dialog = page.getByRole('dialog').first();
  const seller = dialog.getByRole('combobox', { name: /البائع/ });
  await seller.fill('أمين المكرر');
  await page.getByRole('option', { name: /^إضافة/ }).click(); // no prompt: the name is new
  await expect(seller).toHaveValue('أمين المكرر');
  await seller.click();
  await seller.fill('أمين المكرر'); // the very same name: «إضافة» is still offered for a Seller
  await page.getByRole('option', { name: /^إضافة/ }).click();
  const ask = page.getByText('يوجد بائع بنفس الاسم، هل تريد المتابعة؟');
  await expect(ask).toBeVisible();
  await page.screenshot({ path: info.outputPath('duplicate-375.png') });
  await info.attach('duplicate-375', { path: info.outputPath('duplicate-375.png'), contentType: 'image/png' });
  expect((await page.getByRole('button', { name: 'لا' }).boundingBox())?.height ?? 0).toBeGreaterThanOrEqual(44);
  await page.getByRole('button', { name: 'لا' }).click();
  await expect(ask).toBeHidden();
  await seller.click();
  await expect(page.getByRole('option', { name: 'امين المكرر' })).toHaveCount(0);
  await seller.fill('امين المكرر');
  await page.getByRole('option', { name: /^إضافة/ }).click();
  await page.getByRole('button', { name: 'نعم' }).click();
  await expect(seller).toHaveValue('امين المكرر');
});
