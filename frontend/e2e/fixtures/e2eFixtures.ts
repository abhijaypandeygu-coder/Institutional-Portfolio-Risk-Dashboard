import { test as base, expect } from '@playwright/test';
import { WorkspacePage } from '../pages/WorkspacePage';

export const BACKEND_URL = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8000';

type E2EFixtures = {
  workspace: WorkspacePage;
  seededPortfolio: { portfolio_id: string; portfolio_code: string; portfolio_name: string };
  pageErrors: Error[];
};

export const test = base.extend<E2EFixtures>({
  pageErrors: async ({ page }, use) => {
    const errors: Error[] = [];
    page.on('pageerror', (err) => errors.push(err));
    await use(errors);
  },

  workspace: async ({ page }, use) => {
    const wp = new WorkspacePage(page);
    await use(wp);
  },

  seededPortfolio: async ({ request }, use) => {
    const suffix = `${Date.now().toString(36).toUpperCase()}`;
    const code = `E2E_PORT_${suffix}`;
    const name = `E2E Institutional Fund ${suffix}`;
    const res = await request.post(`${BACKEND_URL}/api/v1/portfolios`, {
      data: {
        portfolio_code: code,
        portfolio_name: name,
        short_name: `E2E${suffix.slice(-4)}`,
        base_currency: 'USD',
        market_scope: 'UNITED_STATES',
      },
    });
    expect(res.status()).toBe(201);
    const body = await res.json();
    await use({
      portfolio_id: body.portfolio_id,
      portfolio_code: body.portfolio_code,
      portfolio_name: body.portfolio_name,
    });
  },
});

export { expect };
