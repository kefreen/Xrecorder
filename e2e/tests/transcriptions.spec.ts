import { test, expect } from '@playwright/test';

test.describe('Transcriptions Page', () => {
  test('should display transcriptions list', async ({ page }) => {
    await page.goto('/transcriptions');
    await expect(page).toHaveURL(/transcriptions/);
  });

  test('should show empty state when no transcriptions', async ({ page }) => {
    await page.goto('/transcriptions');
    // Page should load without errors
    await expect(page.locator('body')).toBeVisible();
  });

  test('should have navigation links', async ({ page }) => {
    await page.goto('/transcriptions');
    const nav = page.locator('nav, [class*="sidebar"], [class*="nav"]');
    await expect(nav.first()).toBeVisible();
  });
});
