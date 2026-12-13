import { test, expect } from '../fixtures/e2eFixtures';

test.describe('E2E Portfolio, Accounting, Valuation & Quantitative Risk Workflows @smoke @critical', () => {
  test('selects seeded portfolio and traverses Overview, Accounting, Valuation, Risk, Factor, Liquidity, Stress & Explainable UX', async ({
    workspace,
    seededPortfolio,
    pageErrors,
  }) => {
    await workspace.goto();

    // Verify backend-seeded portfolio appears in the live UI portfolio selector
    await expect(
      workspace.portfolioSelect.locator(`option[value="${seededPortfolio.portfolio_id}"]`)
    ).toHaveCount(1);
    await workspace.selectPortfolio(seededPortfolio.portfolio_id);

    const riskViews = [
      'Overview',
      'Accounting & Positions',
      'Cross-Asset Valuation',
      'IPV & Price Controls',
      'Risk Framework',
      'Factors & Attribution',
      'Liquidity',
      'Stress Testing',
      'Explainable Risk & UX',
    ];

    for (const viewLabel of riskViews) {
      await workspace.navigateToView(viewLabel);
    }

    expect(pageErrors).toEqual([]);
  });
});
