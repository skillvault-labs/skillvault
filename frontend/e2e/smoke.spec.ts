import { expect, test } from '@playwright/test';

test.describe('SkillVault frontend smoke', () => {
  test('landing page renders editorial headline and navigation', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('heading', { name: /Prove what you know\./i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Get Started/i }).first()).toBeVisible();
    await expect(page.getByRole('link', { name: /Sign In/i }).first()).toBeVisible();
  });

  test('protected dashboard route redirects to sign-in', async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page.getByRole('heading', { name: /Sign in to SkillVault/i })).toBeVisible();
  });

  test('public invalid share token shows unavailable notice', async ({ page }) => {
    await page.route('**/api/v1/public/portfolios/invalid-token', (route) =>
      route.fulfill({
        status: 404,
        contentType: 'application/json',
        body: JSON.stringify({ error: { code: 'NOT_FOUND', message: 'Shared portfolio not found or expired' } }),
      }),
    );
    await page.goto('/p/invalid-token');
    await expect(page.getByText(/Portfolio unavailable/i)).toBeVisible();
  });
});
