# Security & Threat Model (`M26`)

## 1. Trust Boundaries

```mermaid
flowchart LR
    User["Authenticated User / Browser"] -->|"TLS / Localhost + JWT"| Boundary1["API Edge Middleware (M26)"]
    Boundary1 -->|"RBAC + Maker-Checker (M27)"| Core["Modular Monolith Services (M01-M30)"]
    Core -->|"Parameterized SQLAlchemy 2.x"| DB[("PostgreSQL + Encrypted Secrets")]
    Feeds["External Market Feeds"] -->|"M01/M02 Adapters + M03 Validation"| Core
```

## 2. Protected Asset Inventory

- User credentials, JWT signing keys, and API provider secrets (`M26`).
- Portfolio holdings, transactions, cash balances, and client mandates (`M07`, `M08`).
- Valuation overrides, risk-limit configurations, and model approvals (`M09`, `M18`, `M21`, `M27`).
- Immutable audit trail and lineage records (`M22`).

## 3. STRIDE Threat Model Summary

| Threat Category | Example Scenario | Implemented Mitigation |
|---|---|---|
| **Spoofing** | Forged API identity or stolen token | JWT signature verification, expiration enforcement (`M26`) |
| **Tampering** | Unauthorized price/NAV override or limit change | RBAC enforcement + `M27` maker-checker dual control + `M22` audit trail |
| **Repudiation** | Disputed manual override or trade-control bypass | Immutable `M22` audit events with actor ID, timestamp, and before/after state |
| **Information Disclosure** | Leakage of `.env` secrets or stack traces | Environment-based secret loading, sanitized API errors, security headers |
| **Denial of Service** | Unbounded Monte Carlo / VaR calculation flood | `M20`/`M30` concurrency & latency controls, rate/payload validation |
| **Elevation of Privilege** | Maker approving own override or model promotion | Segregation-of-duties checks preventing self-approval (`M26`/`M27`) |

## 4. Residual Risks (Local-First Context)

- **Single-Host Trust:** Local-first deployment relies on host OS security and local `.env`/database permissions rather than hardware HSMs or enterprise SSO/IdP.
- **No Cloud WAF:** Direct localhost exposure is intended; any external exposure requires a reverse proxy with TLS termination and network ACLs.
