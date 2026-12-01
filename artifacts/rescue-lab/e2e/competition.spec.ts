/** Platform: home tools, navigation, validation, sensitivity, removed pages and security headers — on the real platform. */
import { test, expect, setLang } from './fixtures';

const num = (s: string | null) => Number.parseFloat((s ?? '').replace(/[^\d.\-]/g, ''));

test('research workspace shows the platform tools and a live network demo, with no study or pitch content', async ({ page, consoleErrors }) => {
  await setLang(page, 'en');
  await page.goto('/workspace');
  await expect(page.getByTestId('home-headline')).toBeVisible();
  await expect(page.getByTestId('link-home').locator('svg').first()).toBeVisible();
  for (const id of ['home', 'workspace']) await expect(page.getByTestId(`link-nav-${id}`)).toBeVisible();
  for (const id of ['lab', 'vascular', 'results', 'runs', 'compare', 'validation', 'model']) await expect(page.getByTestId(`tool-${id}`)).toBeVisible();
  await expect(page.getByTestId('button-judge-mode')).toHaveCount(0);
  await expect(page.locator('body')).not.toContainText(/PMID|Stroke 20|Judge Mode/);
  const inflow = page.getByTestId('home-inflow');
  await expect(inflow).toContainText('µL/min');
  const before = num(await inflow.textContent());
  await page.getByTestId('button-home-noreflow').click();
  await expect(page.getByTestId('home-pct')).not.toContainText('100');
  expect(num(await inflow.textContent())).toBeLessThan(before);
  await page.getByTestId('tool-vascular').click();
  await expect(page).toHaveURL(/\/vascular$/);
  void consoleErrors;
});

test('removed pages redirect to the platform home', async ({ page, consoleErrors }) => {
  await setLang(page, 'en');
  for (const p of ['/problem', '/invention', '/evidence', '/judge']) {
    await page.goto(p);
    await expect(page).toHaveURL(/\/$/);
  }
  void consoleErrors;
});

test('validation lab keeps the four verdicts separate and lists the negative finding', async ({ page, consoleErrors }) => {
  test.setTimeout(90_000);
  await setLang(page, 'en');
  await page.goto('/validation');
  await expect(page.getByTestId('verdict-A')).toContainText('PASS', { timeout: 60_000 });
  // B is derived from the pre-registered evidence files: S1 (Poiseuille 1846) passes, S2 (square channel) fails on model form.
  await expect(page.getByTestId('verdict-B')).toContainText(/pass|fail/i);
  await expect(page.getByTestId('study-S1')).toContainText(/PASS/);
  await expect(page.getByTestId('study-S2')).toContainText(/FAIL/);
  await expect(page.getByTestId('text-cause-S2')).toContainText(/not a numerical bug/i);
  // The post-hoc rectangular-engine run is shown beside S2 but never changes its pre-registered verdict.
  await expect(page.getByTestId('text-why-not-S2-R')).toContainText(/not pre-registered/i);
  await expect(page.getByTestId('posthoc-S2-R')).toContainText(/not validation evidence/i);
  await expect(page.getByTestId('text-why-not-S2-R')).toContainText(/not independent evidence/i);
  await expect(page.getByTestId('text-why-not-S2-R')).toContainText(/does not contribute to category B/i);
  await expect(page.getByTestId('posthoc-S2-R')).not.toContainText('PASS');  // no verdict badge on an engine improvement
  await expect(page.getByTestId('text-independent-S1')).toContainText(/independent evidence/i);
  await expect(page.locator('body')).toContainText(/not evidence of agreement with experiments/i);
  await expect(page.getByTestId('verdict-C')).toContainText(/not performed/i);
  // R: regression against the previous build, filed apart from A and stated as environment-dependent.
  await expect(page.getByTestId('verdict-R')).toContainText(/pass|fail/i);
  await expect(page.getByTestId('text-regression-statement')).toContainText(/not a mathematical error/i);
  await expect(page.getByTestId('text-baseline-environment')).toContainText(/NumPy/);
  await expect(page.getByTestId('list-negative-findings')).toBeVisible();
  await expect(page.locator('body')).not.toContainText(/PMID/);
  void consoleErrors;
});

test('sensitivity sweep runs the engine and states a verdict', async ({ page, consoleErrors }) => {
  test.setTimeout(90_000);
  await setLang(page, 'en');
  await page.goto('/results');
  await page.getByTestId('button-run-sensitivity').click();
  await expect(page.getByTestId('chart-sensitivity')).toBeVisible({ timeout: 60_000 });
  await expect(page.getByTestId('text-sensitivity-verdict')).not.toBeEmpty();
  void consoleErrors;
});

test('API: unrelated endpoints are gone', async ({ request }) => {
  for (const u of ['/api/source', '/api/ai/overview', '/api/evidence/overview']) {
    const r = await request.get(u);
    expect(r.status(), u).toBe(404);
  }
});

test('first visit opens in English (LTR); Arabic choice is remembered', async ({ page, consoleErrors }) => {
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('dir', 'ltr');
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  await page.getByTestId('button-lang').click();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  void consoleErrors;
});
