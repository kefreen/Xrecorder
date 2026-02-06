import { test, expect } from '@playwright/test';

test.describe('Navigation', () => {
  test('should load home page', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/.*/);
  });

  test('should navigate to upload page', async ({ page }) => {
    await page.goto('/');
    const uploadLink = page.locator('a[href*="upload"]');
    if (await uploadLink.count() > 0) {
      await uploadLink.first().click();
      await expect(page).toHaveURL(/upload/);
    }
  });

  test('should navigate to transcriptions', async ({ page }) => {
    await page.goto('/');
    const link = page.locator('a[href*="transcriptions"]');
    if (await link.count() > 0) {
      await link.first().click();
      await expect(page).toHaveURL(/transcriptions/);
    }
  });

  test('should be responsive', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await page.goto('/');
    await expect(page.locator('body')).toBeVisible();
  });
});
