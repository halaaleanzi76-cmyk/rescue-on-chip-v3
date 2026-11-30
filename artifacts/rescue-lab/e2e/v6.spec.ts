/** V6 one-sided reperfusion grade inside the V4 dashboard (Research Use Only).
 *  Test 1 always runs. Test 2 needs a real AmTICIS run on disk (not redistributed with the repo):
 *  set AMTICIS_RUN=<path to a .nii.gz run> ; it also writes screenshots to docs/v4/screenshots/. */
import { test, expect, setLang } from './fixtures';
import path from 'node:path';

const DEMO = path.resolve(process.cwd(), '../../docs/v4/demo_inputs');
const SHOTS = path.resolve(process.cwd(), '../../docs/v4/screenshots');
const RUN = process.env.AMTICIS_RUN;

test('V6 card states why it does not run on a raw (not subtracted) upload', async ({ page, consoleErrors }) => {
  test.setTimeout(120_000);
  await setLang(page, 'en');
  await page.goto('/');
  await page.getByTestId('input-upload').setInputFiles(path.join(DEMO, 'case1_SYNTHETIC.dcm'));
  await expect(page.getByTestId('result-card')).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId('v6-card')).toHaveAttribute('data-available', 'no');
  await expect(page.getByTestId('v6-na')).toContainText('already-subtracted');
  void consoleErrors;
});

for (const lang of ['en', 'ar'] as const) {
  test(`V6 grades a real unilateral AmTICIS run when V4 abstains (${lang})`, async ({ page, consoleErrors }) => {
    test.skip(!RUN, 'set AMTICIS_RUN to a local AmTICIS .nii.gz run');
    test.setTimeout(420_000);   // large real run (76 frames); slower when the machine is shared
    await setLang(page, lang);
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto('/');
    await page.getByTestId('select-presub').selectOption('yes');
    await page.getByTestId('select-view').selectOption('S');
    await page.getByTestId('input-upload').setInputFiles(RUN!);
    await expect(page.getByTestId('v6-card')).toHaveAttribute('data-available', 'yes', { timeout: 400_000 });
    await expect(page.getByTestId('v6-band')).toBeVisible();
    await expect(page.getByTestId('v6-score')).toHaveText(/^0\.\d\d$|^1\.00$/);
    await expect(page.getByTestId('v6-confound')).toContainText('0.70');
    await expect(page.getByTestId('v6-confound')).toContainText('0.69');
    await page.screenshot({ path: path.join(SHOTS, `${lang}-v6-amticis-real-run.png`) });
    void consoleErrors;
  });
}
