import { test, expect, BACKEND_URL } from '../fixtures/e2eFixtures';

test.describe('E2E Data Feeds, Governance, Controls, Reconciliation & Security Enforcement @critical', () => {
  test('traverses Data, Calculation, Alerts, Governance, Controls, Reconciliation & Operations views without crashes', async ({
    workspace,
    pageErrors,
  }) => {
    await workspace.goto();

    const governanceViews = [
      'Data Feeds',
      'Data Coverage',
      'Data Quality',
      'Calculation Engine',
      'Risk Alerts',
      'Risk-Model Governance',
      'Formal Methodologies',
      'Institutional Controls',
      'Control Totals & Recon',
      'Governance & Audit',
      'Enterprise Security',
      'Operational Resilience',
      'Testing & Validation',
    ];

    for (const viewLabel of governanceViews) {
      await workspace.navigateToView(viewLabel);
    }

    expect(pageErrors).toEqual([]);
  });

  test('enforces backend RBAC rejection on unauthorized privileged API actions (negative security workflow)', async ({
    request,
  }) => {
    // Missing X-API-Key on privileged feed mutation -> 401 UNAUTHENTICATED
    const unauth = await request.post(`${BACKEND_URL}/api/v1/feeds`, {
      data: {
        feed_code: 'UNAUTH_E2E',
        feed_name: 'Unauthorized Attempt',
        category: 'SIMULATED',
        transport_protocol: 'SIMULATED',
      },
    });
    expect(unauth.status()).toBe(401);
    const body = await unauth.json();
    expect(body.error?.code).toBe('UNAUTHENTICATED');

    // Verify /health probe reports healthy backend state
    const health = await request.get(`${BACKEND_URL}/health`);
    expect(health.status()).toBe(200);
  });
});
