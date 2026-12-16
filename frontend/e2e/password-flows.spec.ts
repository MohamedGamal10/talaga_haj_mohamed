import { expect, test } from '@playwright/test';
import { BASE_URL, CLERK, NEWBIE } from './env.ts';

test('a new user must change the password before any page, then reaches the landing page', async ({ page }) => {
  await page.goto('/review-queue');
  await expect(page.getByRole('heading', { name: 'تسجيل الدخول' })).toBeVisible();
  await expect(page).toHaveURL(/next=%2Freview-queue/);
  await page.getByLabel('اسم المستخدم').fill(NEWBIE.username);
  await page.getByLabel('كلمة المرور').fill(NEWBIE.first);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();

  await expect(page.getByRole('heading', { name: 'تغيير كلمة المرور' })).toBeVisible();
  await page.goto('/entries'); // no other page is reachable before the change
  await expect(page.getByRole('heading', { name: 'تغيير كلمة المرور' })).toBeVisible();

  await page.getByLabel('كلمة المرور الحالية').fill(NEWBIE.first);
  await page.getByLabel(/^كلمة المرور الجديدة/).fill(NEWBIE.changed);
  await page.getByLabel('تأكيد كلمة المرور الجديدة').fill(NEWBIE.changed);
  await page.getByRole('button', { name: 'حفظ' }).click();

  await expect(page.getByRole('heading', { name: 'دخول', exact: true })).toBeVisible();
  await expect(page).toHaveURL(/\/entries$/);
});

test('next with an outside address falls back to the landing page', async ({ page }) => {
  await page.goto('/sign-in?next=%2F%2Fevil.example');
  await page.getByLabel('اسم المستخدم').fill(CLERK.username);
  await page.getByLabel('كلمة المرور').fill(CLERK.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page).toHaveURL(`${BASE_URL}/entries`);
});
