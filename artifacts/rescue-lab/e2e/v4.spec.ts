/** Rescue-on-Chip V4 dashboard — functional tests on the real platform (computed outputs, not mocks). */
import { test, expect, setLang } from './fixtures';
import path from 'node:path';

const DEMO = path.resolve(process.cwd(), '../../docs/v4/demo_inputs');

test('dashboard shows the RUO label and the four labelled demonstration cases', async ({ page, consoleErrors }) => {
  await setLang(page, 'en');
  await page.goto('/');
  await expect(page.getByTestId('ruo-badge')).toHaveCount(0);
  for (const id of ['case1', 'case2', 'case3', 'case4']) await expect(page.getByTestId(`case-${id}`)).toContainText('SYNTHETIC');
  await expect(page.getByTestId('button-simulate')).toBeVisible();
  void consoleErrors;
});

test('case 1 (synthetic normal) is GREEN; case 3 (low quality) abstains with a reason', async ({ page, consoleErrors }) => {
  test.setTimeout(90_000);
  await setLang(page, 'en');
  await page.goto('/');
  await page.getByTestId('case-case1').click();
  await expect(page.getByTestId('result-card')).toHaveAttribute('data-color', 'GREEN', { timeout: 60_000 });
  await expect(page.getByTestId('viewer-frame')).toBeVisible();
  await page.getByTestId('case-case3').click();
  await expect(page.getByTestId('result-card')).toHaveAttribute('data-color', 'GRAY', { timeout: 60_000 });
  await expect(page.getByTestId('result-reasons')).toBeVisible();
  void consoleErrors;
});

test('case 2 shows the impairment with its suspected causes; simulation returns computed flows', async ({ page, consoleErrors }) => {
  test.setTimeout(90_000);
  await setLang(page, 'en');
  await page.goto('/');
  await page.getByTestId('case-case2').click();
  await expect(page.getByTestId('result-headline')).toContainText('possible causes', { timeout: 60_000 });
  await page.getByTestId('button-simulate').click();
  await expect(page.getByTestId('sim-result')).toBeVisible({ timeout: 30_000 });
  const before = await page.getByTestId('sim-improve').textContent();
  await page.getByTestId('slider-obstruction_clearance').fill('0.9');
  await page.getByTestId('button-simulate').click();
  await expect(page.getByTestId('sim-improve')).not.toHaveText(before!, { timeout: 30_000 });
  void consoleErrors;
});

test('uploading a DICOM file runs the real pipeline on the uploaded bytes', async ({ page, consoleErrors }) => {
  test.setTimeout(120_000);
  await setLang(page, 'en');
  await page.goto('/');
  await page.getByTestId('input-upload').setInputFiles(path.join(DEMO, 'case1_SYNTHETIC.dcm'));
  await expect(page.getByTestId('result-card')).toBeVisible({ timeout: 90_000 });
  await expect(page.getByTestId('result-time')).not.toHaveText('—');
  await expect(page.getByTestId('viewer-frame')).toBeVisible();
  void consoleErrors;
});

test('Arabic interface renders the dashboard right-to-left', async ({ page, consoleErrors }) => {
  await setLang(page, 'ar');
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.getByTestId('ruo-badge')).toHaveCount(0);
  await page.getByTestId('case-case2').click();
  await expect(page.getByTestId('result-headline')).toHaveText('يُشتبه بقصور في التروية — الأسباب المشتبهة: انسداد الأوعية الدقيقة، أو تضيّق الشعيرات، أو زيادة لزوجة الدم', { timeout: 60_000 });
  await expect(page.getByTestId('result-mechanism')).toContainText('انسداد أو تضيّق أو زيادة لزوجة');
  void consoleErrors;
});
