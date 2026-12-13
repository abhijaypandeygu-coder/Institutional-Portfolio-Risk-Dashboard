# End-to-End (E2E) Testing Framework (`M29`)

## 1. Repository & User-Journey Audit

- **Frontend Architecture:** Single-page React 18 + TypeScript + Vite application (`frontend/src/App.tsx`, `frontend/src/components/AppShell.tsx`) exposing **25 workspace views** via semantic `<nav aria-label="Dashboard views">` buttons (`aria-current="page"`), `<label>Select active portfolio</label>`, `<button aria-label="Open command palette">`, and responsive mobile `<summary aria-label="Open navigation">`.
- **Authentication UI Disclosure:** The current local-first React workspace renders directly into `AppShell` without a blocking browser login screen; RBAC authentication is enforced on privileged backend endpoints via `X-API-Key` (`M26`). Browser login/logout UI workflows are therefore classified as `Not applicable to current implementation` until a browser login screen is added, while backend RBAC rejection (`401 UNAUTHENTICATED`) is actively verified in E2E.
- **Browser Automation Framework:** Playwright (`@playwright/test`) configured in [playwright.config.ts](../../frontend/playwright.config.ts) with managed isolated FastAPI (`e2e_test.db`) + Vite `webServer` startup, `trace: 'retain-on-failure'`, `screenshot: 'only-on-failure'`, `video: 'retain-on-failure'`, HTML report, and JUnit XML (`e2e-results/junit-e2e.xml`).

## 2. Business-Workflow Coverage Matrix

| Workflow | Modules | Spec File | Status | Latest Result |
|---|---|---|---|---|
| **Workspace Shell, Accessibility & Responsive Mobile (`375x812`)** | `M25` | `01-workspace-navigation-and-accessibility.spec.ts` | `Fully covered for implemented workflow scope` | `PASSED` |
| **W1/W3/W4. Portfolio Selection, Accounting, Valuation, Exposure, Risk, Factor, Liquidity, Stress & Explainable UX** | `M07`–`M17`, `M25` | `02-portfolio-valuation-and-risk-workflows.spec.ts` | `Partially covered` (seeds live portfolio, selects in UI, verifies all 9 views render live backend data without `ErrorBoundary` or `pageerror`) | `PASSED` |
| **W2/W5/W6/W7/W8. Data Feeds, Quality, Calculation Engine, Alerts, Model Governance, Controls, Reconciliation & Audit** | `M01`–`M03`, `M18`–`M24`, `M28`–`M30` | `03-governance-controls-reconciliation-and-reporting.spec.ts` | `Partially covered` (verifies all 13 governance/control/ops views render live API responses cleanly; deep multi-step form/download journeys remain future expansion) | `PASSED` |
| **Negative Security Workflow (Unauthorized API Mutation)** | `M26`, `M27` | `03-governance-controls-reconciliation-and-reporting.spec.ts` | `Fully covered for implemented workflow scope` (`401 UNAUTHENTICATED` + `/health` `200`) | `PASSED` |
| **Browser Login / Session Expiry UI** | `M26`, `M25` | — | `Not applicable to current implementation` (local-first workspace has no login form yet) | — |

## 3. Exact Execution Commands

```bash
# Install Playwright Chromium (once per machine/CI runner)
cd frontend && npm ci && npx playwright install chromium

# Run full E2E suite (auto-starts isolated backend + Vite frontend)
cd frontend && npm run test:e2e

# Run fast PR smoke suite
cd frontend && npm run test:e2e:smoke

# Run headed mode for interactive debugging
cd frontend && npx playwright test --headed
```
