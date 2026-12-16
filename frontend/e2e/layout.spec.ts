import { expect, test, type Page } from '@playwright/test';
import { ADMIN } from './env.ts';

const WIDTHS = [375, 768, 1024, 1366] as const;
const MIN_TARGET = 44;

async function signedIn(page: Page, path: string) {
  await page.goto('/');
  await page.getByLabel('اسم المستخدم').fill(ADMIN.username);
  await page.getByLabel('كلمة المرور').fill(ADMIN.password);
  await page.getByRole('button', { name: 'دخول', exact: true }).click();
  await expect(page).toHaveURL(/\/(entries|review-queue)$/);
  await page.goto(path);
}

/** Every visible control (button, link, input, checkbox...) must be tappable: at least 44 px in both directions. */
async function smallTargets(page: Page) {
  return page.evaluate((min) => {
    const selector = 'button, a[href], input:not([type=hidden]), select, textarea, [role=button], [role=checkbox], [role=menuitem], [role=tab]';
    const bad: string[] = [];
    for (const el of document.querySelectorAll<HTMLElement>(selector)) {
      const box = el.getBoundingClientRect();
      const visible = box.width > 0 && box.height > 0 && getComputedStyle(el).visibility !== 'hidden';
      if (!visible) continue;
      // A checkbox input is covered by its 44 px label row: measure the clickable label when there is one.
      const wrapper: HTMLElement | null = el instanceof HTMLInputElement && el.type === 'checkbox' ? el.closest('label, .mantine-Checkbox-root') : null;
      const target: HTMLElement = wrapper ?? el;
      const b = target.getBoundingClientRect();
      if (b.width < min || b.height < min) bad.push(`${el.tagName} "${(el.getAttribute('aria-label') ?? el.textContent).trim().slice(0, 30)}" ${Math.round(b.width)}x${Math.round(b.height)}`);
    }
    return bad;
  }, MIN_TARGET);
}

for (const width of WIDTHS) {
  for (const [name, open] of [
    ['sign-in', async (p: Page) => { await p.goto('/sign-in'); }],
    ['entries', async (p: Page) => { await signedIn(p, '/entries'); await p.locator('.rt-table, .rt-cards').first().waitFor(); }],
    ['exits', async (p: Page) => { await signedIn(p, '/exits'); await p.locator('.rt-table, .rt-cards').first().waitFor(); }],
    ['basic-data', async (p: Page) => { await signedIn(p, '/basic-data'); await p.locator('.rt-table, .rt-cards').first().waitFor(); }],
    ['users', async (p: Page) => { await signedIn(p, '/users'); await p.locator('.rt-table, .rt-cards').first().waitFor(); }],
    ['more', async (p: Page) => { await signedIn(p, '/more'); }],
  ] as const) {
    test(`${name} at ${width}px: no sideways page scroll, no target under 44px`, async ({ page }, info) => {
      await page.setViewportSize({ width, height: 800 });
      await open(page);
      await page.waitForLoadState('networkidle');
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBeLessThanOrEqual(0);
      expect(await smallTargets(page)).toEqual([]);
      await page.screenshot({ path: info.outputPath(`${name}-${width}.png`), fullPage: true });
      await info.attach(`${name}-${width}`, { path: info.outputPath(`${name}-${width}.png`), contentType: 'image/png' });
    });
  }
}
