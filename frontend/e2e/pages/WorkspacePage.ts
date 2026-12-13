import { expect, type Locator, type Page } from '@playwright/test';

export class WorkspacePage {
  readonly page: Page;
  readonly mainContent: Locator;
  readonly sidebarNav: Locator;
  readonly portfolioSelect: Locator;
  readonly commandPaletteButton: Locator;
  readonly skipLink: Locator;

  constructor(page: Page) {
    this.page = page;
    this.mainContent = page.locator('#main-content');
    this.sidebarNav = page.getByRole('navigation', { name: 'Dashboard views' }).first();
    this.portfolioSelect = page.getByLabel('Select active portfolio');
    this.commandPaletteButton = page.getByRole('button', { name: 'Open command palette' });
    this.skipLink = page.getByRole('link', { name: 'Skip to content' });
  }

  async goto() {
    await this.page.goto('/');
    await expect(this.mainContent).toBeVisible();
  }

  async navigateToView(viewLabel: string) {
    const navBtn = this.sidebarNav.getByRole('button', { name: viewLabel, exact: true });
    await expect(navBtn).toBeVisible();
    await navBtn.click();
    await expect(navBtn).toHaveAttribute('aria-current', 'page');
    await expect(this.mainContent).toBeVisible();
    // Verify ErrorBoundary fallback was not triggered
    await expect(this.page.getByText('Something went wrong')).toHaveCount(0);
  }

  async selectPortfolio(portfolioId: string) {
    await expect(this.portfolioSelect).toBeVisible();
    await this.portfolioSelect.selectOption(portfolioId);
    await expect(this.portfolioSelect).toHaveValue(portfolioId);
  }
}
