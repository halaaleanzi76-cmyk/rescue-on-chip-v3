/** Experiment I — blind unseen cases loaded through the REAL frontend (run with BLIND=1 after the freeze).
 * Inputs: docs/v4/evidence/blind_inputs/*.dcm (+ manifest.json with expected outcomes, written at generation time).
 * Outputs: blind_screenshots/*.png and blind_results.json (observed colour, TPAI, reliability, client-side time). */
import { test, expect, setLang } from './fixtures';
import fs from 'node:fs';
import path from 'node:path';

const DIR = path.resolve(__dirname, '../../../docs/v4/evidence');
test.skip(!process.env.BLIND, 'set BLIND=1 to run the blind evaluation');

test('blind unseen cases through the frontend', async ({ page }) => {
  test.setTimeout(30 * 60_000);
  const manifest = JSON.parse(fs.readFileSync(path.join(DIR, 'blind_inputs', 'manifest.json'), 'utf-8'));
  fs.mkdirSync(path.join(DIR, 'blind_screenshots'), { recursive: true });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await setLang(page, 'en');
  const results: Record<string, unknown>[] = [];
  for (const m of manifest) {
    await page.goto('/');                       // fresh page per case: no stale result can be captured
    await expect(page.getByTestId('result-card')).toHaveCount(0);
    const t0 = Date.now();
    await page.getByTestId('input-upload').setInputFiles(path.join(DIR, 'blind_inputs', m.file));
    await expect(page.getByTestId('analyzing')).toBeHidden({ timeout: 120_000 });
    await expect(page.getByTestId('result-card')).toBeVisible({ timeout: 120_000 });
    const ms = Date.now() - t0;
    const color = await page.getByTestId('result-card').getAttribute('data-color');
    const headline = await page.getByTestId('result-headline').textContent();
    const tpai = await page.getByTestId('result-tpai').textContent();
    const rel = await page.getByTestId('result-reliability').textContent();
    const server = await page.getByTestId('result-time').textContent();
    await page.screenshot({ path: path.join(DIR, 'blind_screenshots', `${m.id}.png`) });
    results.push({ ...m, observed_color: color, observed_headline: headline, observed_tpai: tpai, observed_reliability: rel,
      client_upload_to_result_ms: ms, server_compute: server });
  }
  fs.writeFileSync(path.join(DIR, 'blind_results.json'), JSON.stringify(results, null, 1));
});
