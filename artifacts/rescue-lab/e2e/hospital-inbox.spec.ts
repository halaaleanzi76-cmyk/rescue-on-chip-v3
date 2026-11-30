/** The dashboard shows the platform's DICOM receiver (studies sent by a hospital PACS). Research Use Only. */
import { test, expect, setLang } from './fixtures';

for (const lang of ['en', 'ar'] as const) {
  test(`hospital inbox is visible and the DICOM receiver is listening (${lang})`, async ({ page, consoleErrors }) => {
    await setLang(page, lang);
    await page.goto('/');
    await expect(page.getByTestId('hospital-inbox')).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId('inbox-receiver')).toHaveAttribute('data-listening', 'yes');
    await expect(page.getByTestId('inbox-receiver')).toContainText('RESCUE_NODE');
    void consoleErrors;
  });
}
