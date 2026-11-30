/** V7 two-view reperfusion grade inside the V4 dashboard (Research Use Only).
 *  Needs the two views of one real AmTICIS injection on disk (not redistributed with the repo):
 *  AMTICIS_RUN_S=<lateral .nii.gz>  AMTICIS_RUN_C=<frontal .nii.gz> ; writes screenshots to docs/v4/screenshots/. */
import { test, expect, setLang } from './fixtures';
import path from 'node:path';

const SHOTS = path.resolve(process.cwd(), '../../docs/v4/screenshots');
const S = process.env.AMTICIS_RUN_S;
const C = process.env.AMTICIS_RUN_C;

for (const lang of ['en', 'ar'] as const) {
  test(`V7 grades a real injection from its frontal + lateral runs (${lang})`, async ({ page, consoleErrors }) => {
    test.skip(!S || !C, 'set AMTICIS_RUN_S and AMTICIS_RUN_C to the two views of one local AmTICIS injection');
    test.setTimeout(480_000);
    await setLang(page, lang);
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto('/');
    await page.getByTestId('select-presub').selectOption('yes');
    await page.getByTestId('select-view').selectOption('S');
    await page.getByTestId('input-second-view').setInputFiles(C!);
    await expect(page.getByTestId('clear-second-view')).toBeVisible();
    await page.getByTestId('input-upload').setInputFiles(S!);
    await expect(page.getByTestId('v7-card')).toHaveAttribute('data-available', 'yes', { timeout: 460_000 });
    await expect(page.getByTestId('v7-band')).toBeVisible();
    await expect(page.getByTestId('v7-score')).toHaveText(/^0\.\d\d$|^1\.00$/);
    await expect(page.getByTestId('v7-perf')).toContainText('0.77');
    await expect(page.getByTestId('v6-card')).toHaveAttribute('data-available', 'yes');
    await page.screenshot({ path: path.join(SHOTS, `${lang}-v7-amticis-two-view.png`) });
    void consoleErrors;
  });
}
