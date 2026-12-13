# Data Dictionary & Canonical Schema Standards

The Institutional Portfolio Risk Dashboard stores all authoritative reference, accounting, valuation, risk, and governance records in PostgreSQL via SQLAlchemy 2.x (`Base.metadata`, **930 tables** verified from model inspection).

## 1. Financial & Data Conventions

| Convention | Standard | Notes |
|---|---|---|
| **Monetary & Quantity Precision** | `NUMERIC` / Python `Decimal` | Avoids IEEE-754 binary rounding drift in holdings, cash, NAV, and control totals |
| **Timestamps & Timezones** | UTC-aware `DateTime(timezone=True)` | Market close times are stored alongside exchange timezone metadata and normalized to UTC |
| **Canonical Identifiers** | `instrument_id`, `portfolio_id`, `account_id`, `calculation_run_id` | Prevents cross-module symbol/ticker collisions across NSE, BSE, NYSE, NASDAQ, and OTC |
| **Point-in-Time Reconstruction** | `effective_from` / `effective_to` / `as_of_date` | Corporate actions (`M05`), prices (`M09`), and holdings (`M08`) preserve historical state |
| **Flexible Payloads** | PostgreSQL `JSONB` | Used for controlled metadata, scenario shocks, and audit event payloads (`M22`) |

## 2. Schema Inventory

- [Complete SQLAlchemy Table & Column Inventory (930 Tables)](database-overview.md)

## 3. Financial Terminology

- **NAV (Net Asset Value):** Total mark-to-market asset value plus accrued cash/receivables minus liabilities (`M08`/`M09`), reconciled via `M03` control totals.
- **Point-in-Time (PIT):** Data as known on a historical `as_of_date` without look-ahead bias from later restatements or corporate-action adjustments.
- **Control Total:** Automated sum/count checksum comparing source records against downstream accounting/valuation tables (`M03`).
- **IPV (Independent Price Verification):** Comparison of primary valuation prices against independent secondary market or model references (`M09`).
