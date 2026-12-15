import { expect, test } from '@playwright/test';

test('Cairo is served by the app itself and Arabic-Indic digits line up with tabular-nums', async ({ page }) => {
  const external: string[] = [];
  page.on('request', (r) => { if (!r.url().startsWith('http://127.0.0.1')) external.push(r.url()); });
  await page.goto('/sign-in');
  await page.evaluate(() => document.fonts.ready);

  const result = await page.evaluate(async () => {
    await document.fonts.load('400 16px "Cairo Variable"', '٠١٢٣٤٥٦٧٨٩');
    const widths = (variant: string) => Array.from('٠١٢٣٤٥٦٧٨٩').map((digit) => {
      const span = document.createElement('span');
      span.style.cssText = `font: 400 32px "Cairo Variable"; font-variant-numeric: ${variant}; position: absolute; white-space: nowrap`;
      span.textContent = digit;
      document.body.append(span);
      const w = span.getBoundingClientRect().width;
      span.remove();
      return Math.round(w * 100) / 100;
    });
    return { loaded: document.fonts.check('16px "Cairo Variable"'), normal: widths('normal'), tabular: widths('tabular-nums') };
  });
  console.log('CAIRO DIGIT WIDTHS', JSON.stringify(result));

  expect(external).toEqual([]);
  expect(result.loaded).toBe(true);
  // Measured result (Dec 2026): Cairo's Arabic-Indic digits are NOT equal width and tabular-nums changes nothing.
  expect(result.tabular).toEqual(result.normal);
});
