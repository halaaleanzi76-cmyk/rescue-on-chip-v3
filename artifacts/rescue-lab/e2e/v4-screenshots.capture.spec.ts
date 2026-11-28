/** V4 dashboard screenshots into docs/v4/screenshots (CAPTURE=1 npx playwright test e2e/v4-screenshots.capture.spec.ts --project=desktop). */
import { test, expect, setLang } from './fixtures';

test.skip(!process.env.CAPTURE, 'set CAPTURE=1 to capture V4 screenshots');
const OUT = '../../docs/v4/screenshots';

for (const lang of ['en', 'ar'] as const) {
  test(`v4 dashboard screenshots ${lang}`, async ({ page }) => {
    test.setTimeout(240_000);
    await page.setViewportSize({ width: 1440, height: 1000 });
    await setLang(page, lang);
    await page.goto('/');
    await expect(page.getByTestId('v4-dashboard')).toBeVisible();
    await page.screenshot({ path: `${OUT}/${lang}-00-empty.png` });
    for (const c of ['case1', 'case2', 'case3', 'case4']) {
      await page.getByTestId(`case-${c}`).click();
      await expect(page.getByTestId('result-card')).toBeVisible({ timeout: 60_000 });
      await page.waitForTimeout(800);
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({ path: `${OUT}/${lang}-${c}.png` });
      if (c === 'case2') {
        await page.getByTestId('toggle-vessels').click().catch(() => {});
        await page.waitForTimeout(400);
        await page.getByTestId('viewer').screenshot({ path: `${OUT}/${lang}-case2-viewer-vessels.png` });
        await page.getByTestId('toggle-vessels').click().catch(() => {});
        await page.getByTestId('button-simulate').click();
        await expect(page.getByTestId('sim-result')).toBeVisible({ timeout: 60_000 });
        await page.waitForTimeout(500);
        await page.getByTestId('simulate-card').screenshot({ path: `${OUT}/${lang}-case2-simulation.png` });
        await page.getByTestId('simulate-card').scrollIntoViewIfNeeded();
        await page.screenshot({ path: `${OUT}/${lang}-case2-after-simulation.png` });
      }
    }
  });
}
