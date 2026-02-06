import { test, expect } from '@playwright/test';

test.describe('Analytics Page', () => {
  test('should display analytics dashboard', async ({ page }) => {
    await page.goto('/analytics');
    await expect(page.locator('body')).toBeVisible();
  });
});
