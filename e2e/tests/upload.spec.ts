import { test, expect } from '@playwright/test';

test.describe('Upload Page', () => {
  test('should display upload form', async ({ page }) => {
    await page.goto('/upload');
    await expect(page.locator('text=Upload')).toBeVisible();
  });

  test('should show dropzone area', async ({ page }) => {
    await page.goto('/upload');
    const dropzone = page.locator('[class*="dropzone"], [class*="upload"]');
    await expect(dropzone.first()).toBeVisible();
  });

  test('should show supported file types', async ({ page }) => {
    await page.goto('/upload');
    const content = await page.textContent('body');
    expect(content).toContain('mp3');
  });

  test('should navigate to transcriptions after upload hint', async ({ page }) => {
    await page.goto('/upload');
    const link = page.locator('a[href*="transcriptions"]');
    if (await link.count() > 0) {
      await link.first().click();
      await expect(page).toHaveURL(/transcriptions/);
    }
  });
});
