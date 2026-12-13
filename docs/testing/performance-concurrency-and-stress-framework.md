# Performance, Concurrency & Stress Testing Framework (`M29.06`)

## 1. Repository Assessment & Tooling Selection

- **Existing Capabilities Reused:**
  - `PerformanceBenchmarkService` ([benchmark_service.py](../../backend/app/modules/infrastructure_platform/testing_infrastructure/services/benchmark_service.py)) for synchronous warmup/measured `min/mean/p50/p95/p99/max` latency and `psutil` RSS memory delta.
  - `M30` `WorkloadConcurrencyController`, `DataFreshnessPolicy`, and `ScaleAndLatencyService` ([scale_and_latency.py](../../backend/app/modules/operational_resilience/scale_and_latency.py)) for interactive vs batch back-pressure and stale-data blocking.
- **M29.06 Extensions Implemented:**
  - [performance_stress_harness.py](../../backend/app/modules/quality_validation/performance_stress_harness.py): `enforce_stress_test_safety` (blocks `ENVIRONMENT=production` and unbounded ceilings), deterministic dataset tiers (`SMALL` 10 / `MEDIUM` 50 / `LARGE` 250 / `EXTREME` 1,000 securities with exact analytical `Decimal` totals), workload profiles (`LIGHT`, `NORMAL`, `HEAVY`, `PEAK`, `BURST`), `run_async_workload` (`psutil` CPU/RSS + `tracemalloc` peak KB + thread count + `p50/p90/p95/p99`), and `compare_against_performance_baseline`.
  - **Zero Unnecessary Dependencies:** Built directly on `pytest`, `asyncio`, `httpx.AsyncClient`, `psutil`, and stdlib `tracemalloc`.

---

## 2. M29.06 Capability Coverage & Measured Execution Evidence

| Capability | Suite | Scenario & Dataset | Financial & Safety Verification | Measured Result |
|---|---|---|---|---|
| **M29.06.01 Calculation Benchmarks** | `test_m29_06_api_calc_and_db_benchmarks.py` & `test_benchmarks.py` | `SMALL` (10), `MEDIUM` (50), `LARGE` (250 securities, 504 obs): Exposure, Vol, VaR/ES, Bond DCF, BSM | Exact `Decimal` gross/net equality & `ES >= VaR > 0` | `PASSED` (`LARGE` P95 < `250ms`, Exposure > `500 ops/s`, Vol > `1,000 ops/s`) |
| **M29.06.02 API Load Testing** | `test_m29_06_api_calc_and_db_benchmarks.py` | `NORMAL` mixed read/write (`GET /health`, `/portfolios`, `/instruments/`, `/exports/datasets`, `POST /portfolios`) | `0.0%` error rate under `tracemalloc` + SQLite `WAL` | `PASSED` |
| **M29.06.03 Database Performance** | `test_m29_06_api_calc_and_db_benchmarks.py` | `EXPLAIN QUERY PLAN` on `feed_registry.feed_code`, 18 concurrent RW ops, mid-session exception cleanup | Index lookup verified (`INDEX`), zero leaked session locks | `PASSED` (P95 < `800ms`) |
| **M29.06.04 Concurrent Execution** | `test_m29_06_concurrency_and_race_isolation.py` | 12 concurrent multi-portfolio exposure/VaR tasks + 12 interleaved `READ_ONLY` (`403`) vs `OPERATOR` (`201`) calls | Zero cross-portfolio contamination, zero RBAC context bleed | `PASSED` |
| **M29.06.05 Race Condition & Isolation** | `test_m29_06_concurrency_and_race_isolation.py` | 8 simultaneous `POST /api/v1/calculations` with shared `idempotency_key` + 5-event + duplicate `PositionManagementService` roll-forward | Caught & fixed TOCTOU race **`BUG-M20-007`**; deduplicates to `1` `run_id`, net position `100` (`v6`) | `PASSED` |
| **M29.06.06 & .08 Capacity & Spike** | `test_m29_06_capacity_stress_spike_soak_recovery.py` | 15 interactive + 5 batch burst into `WorkloadConcurrencyController(6, 2)` + 48-request `BURST` API spike -> post-spike `LIGHT` drain | Deterministic `BACKPRESSURE_*_LIMIT` rejection, 100% slot drain (`0` active), post-spike P95 < `500ms` | `PASSED` |
| **M29.06.07 Extreme Stress & Safety** | `test_m29_06_capacity_stress_spike_soak_recovery.py` | `EXTREME` 1,000-security, 756-obs portfolio + 15-min stale quote freshness evaluation | Exact `Decimal` exposure match; stale input flagged `STALE` with `calculation_allowed=False` | `PASSED` |
| **M29.06.09 Soak & Endurance** | `test_m29_06_capacity_stress_spike_soak_recovery.py` | Configurable multi-wave mixed API + calculation endurance (`M29_SOAK_WAVES`, default 5x15=75 ops) | Retained `tracemalloc` delta < `25 MB`, thread growth <= `+3` | `PASSED` |
| **M29.06.10–13 Telemetry, Baselines & Recovery** | All `test_m29_06_*.py` + [performance_baselines_v1.json](../../backend/tests/performance/baselines/performance_baselines_v1.json) | Per-op timeout (`0.05s`), DB `ConnectionError` rollback, `M20` worker crash (`FAILED`), immediate `/health` recovery | Zero ghost DB writes, failed run never marked `COMPLETED` | `PASSED` |

---

## 3. Identified Bottlenecks & Known Limitations

1. **SQLite Single-Writer Lock in Local Dev/Test:** Concurrent `POST /api/v1/portfolios` writes serialize at the SQLite file lock (~2–5s tail P95 under `tracemalloc`), whereas PostgreSQL 15 uses row-level MVCC. Enabling `PRAGMA journal_mode=WAL` and `busy_timeout=30000` in [database.py](../../backend/app/core/database.py) eliminated lock failures for mixed reader/writer workloads.
2. **TOCTOU Idempotency Race (`BUG-M20-007` — Resolved):** Discovered during `M29.06.05` race testing in `CalculationEngineService.submit_run` and resolved via loop-safe `_get_idempotency_lock()` + `IntegrityError` rollback/re-select fallback, with permanent regression coverage in `test_resolved_defects_corpus.py`.
3. **Extended Multi-Hour Soak Runs:** Default CI runs 5 endurance waves (~75 operations) to keep PR feedback fast; multi-hour endurance runs are supported on dedicated hosts by setting `M29_SOAK_WAVES=200 M29_SOAK_OPS_PER_WAVE=100`.

---

## 4. Exact Execution Commands

```bash
# Run complete M29.06 performance, load, concurrency, stress, spike, soak & recovery suite
python -m pytest backend/tests/performance --junitxml=junit-performance.xml -v

# Run targeted M29.06 categories
python -m pytest -m load_test -v
python -m pytest -m concurrency_test -v
python -m pytest -m "stress_test or spike_test" -v
python -m pytest -m "soak_test or recovery_test" -v

# Run extended endurance soak profile locally
M29_SOAK_WAVES=50 M29_SOAK_OPS_PER_WAVE=40 python -m pytest -m soak_test -v
```
