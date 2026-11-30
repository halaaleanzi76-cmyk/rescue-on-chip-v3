/** Records a ~75 s demo walkthrough of the real V4 dashboard (CAPTURE=1 npx playwright test e2e/v4-demo-video.capture.spec.ts --project=desktop).
 *  Output: docs/v4/video/frames-<lang>/ (JPEG stills) -> assembled into docs/v4/video/<lang>-demo.webp. Everything shown is computed live by the platform; demo cases are SYNTHETIC. */
import { test, expect, setLang } from './fixtures';
import fs from 'node:fs';
import path from 'node:path';

test.skip(!process.env.CAPTURE, 'set CAPTURE=1 to record the demo video');
const OUT = path.join(process.cwd(), '../../docs/v4/video');

for (const lang of ['en', 'ar'] as const) {
  test(`demo video ${lang}`, async ({ browser }) => {
    test.setTimeout(300_000);
    fs.mkdirSync(OUT, { recursive: true });
    // frame capture (no video codec needed): JPEG stills every ~250 ms, assembled into an animated WebP afterwards
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();
    const FR = path.join(OUT, `frames-${lang}`); fs.mkdirSync(FR, { recursive: true });
    let n = 0, recording = true;
    const rec = (async () => {
      while (recording) {
        const t0 = Date.now();
        try { await page.screenshot({ path: path.join(FR, `${String(n).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 70 }); n++; } catch { /* page busy */ }
        const dt = Date.now() - t0; if (dt < 250) await new Promise((r) => setTimeout(r, 250 - dt));
      }
    })();
    await setLang(page, lang);
    await page.goto('/');
    await expect(page.getByTestId('v4-dashboard')).toBeVisible();
    await page.waitForTimeout(2500);
    const slow = (ms: number) => page.waitForTimeout(ms);

    // Case 1: normal -> GREEN; play the run
    await page.getByTestId('case-case1').click();
    await expect(page.getByTestId('result-card')).toBeVisible({ timeout: 60_000 });
    await slow(2500);
    await page.getByTestId('button-play').click(); await slow(5000); await page.getByTestId('button-play').click();
    await page.getByTestId('toggle-ttp').click().catch(() => {}); await slow(2500); await page.getByTestId('toggle-ttp').click().catch(() => {});

    // Case 2: impairment, mechanism indeterminate -> simulate
    await page.getByTestId('case-case2').click();
    await expect(page.getByTestId('result-card')).toHaveAttribute('data-color', 'GRAY', { timeout: 60_000 });
    await slow(4000);
    await page.getByTestId('toggle-raw').click().catch(() => {}); await slow(1800); await page.getByTestId('toggle-processed').click().catch(() => {});
    await page.getByTestId('button-play').click(); await slow(4500); await page.getByTestId('button-play').click();
    await page.getByTestId('button-simulate').scrollIntoViewIfNeeded();
    await page.getByTestId('button-simulate').click();
    await expect(page.getByTestId('sim-result')).toBeVisible({ timeout: 60_000 });
    await slow(4500);
    await page.mouse.wheel(0, -2000); await slow(800);

    // Case 3: low quality -> abstains with reasons
    await page.getByTestId('case-case3').click();
    await expect(page.getByTestId('result-reasons')).toBeVisible({ timeout: 60_000 });
    await slow(5000);

    // Case 4: independent (synthetic) evidence -> YELLOW
    await page.getByTestId('case-case4').click();
    await expect(page.getByTestId('result-card')).toBeVisible({ timeout: 60_000 });
    await slow(5000);

    recording = false; await rec;
    await ctx.close();
    fs.writeFileSync(path.join(FR, 'count.txt'), String(n));
  });
}
