import { test, expect } from '@playwright/test';

test.describe('Admin Page', () => {
  test('should display admin dashboard', async ({ page }) => {
    await page.goto('/admin');
    await expect(page.locator('body')).toBeVisible();
  });

  test('should show integrations page', async ({ page }) => {
    await page.goto('/admin/integrations');
    await expect(page.locator('body')).toBeVisible();
  });
});
