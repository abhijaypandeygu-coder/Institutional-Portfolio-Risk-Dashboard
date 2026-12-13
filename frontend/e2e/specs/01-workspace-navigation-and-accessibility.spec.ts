import { test, expect } from '../fixtures/e2eFixtures';

test.describe('E2E Workspace Shell, Accessibility & Responsive Layout @smoke', () => {
  test('renders FinSight workspace cleanly with accessible landmarks and zero page errors', async ({
    page,
    workspace,
    pageErrors,
  }) => {
    await workspace.goto();

    await expect(page).toHaveTitle(/FinSight|Portfolio|Risk/i);
    await expect(workspace.skipLink).toHaveAttribute('href', '#main-content');
    await expect(workspace.sidebarNav).toBeVisible();
    await expect(workspace.portfolioSelect).toBeVisible();
    await expect(workspace.commandPaletteButton).toBeVisible();

    // Verify Overview is active initially
    const overviewBtn = workspace.sidebarNav.getByRole('button', { name: 'Overview', exact: true });
    await expect(overviewBtn).toHaveAttribute('aria-current', 'page');

    // Keyboard accessibility: open command palette and dismiss with Escape
    await workspace.commandPaletteButton.click();
    await page.keyboard.press('Escape');

    expect(pageErrors).toEqual([]);
  });

  test('supports responsive mobile navigation menu at 375x812 viewport', async ({
    page,
    workspace,
    pageErrors,
  }) => {
    await page.setViewportSize({ width: 375, height: 812 });
    await workspace.goto();

    const mobileToggle = page.locator('summary[aria-label="Open navigation"]');
    await expect(mobileToggle).toBeVisible();
    await mobileToggle.click();

    const mobileNav = page.getByRole('navigation', { name: 'Dashboard views' }).last();
    await expect(mobileNav).toBeVisible();
    await mobileNav.getByRole('button', { name: 'Risk Alerts', exact: true }).click();
    await expect(workspace.mainContent).toBeVisible();

    expect(pageErrors).toEqual([]);
  });
});
