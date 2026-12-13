import React, { useEffect, useState } from 'react';
import { Wallet, ArrowLeftRight, Landmark, FileSpreadsheet, Layers } from 'lucide-react';

interface AccountingOverview {
  portfolio_id: string;
  positions_count: number;
  trades_count: number;
  total_realized_pnl: number;
  latest_nav: number | null;
  derivatives_count: number;
}

interface PositionItem {
  position_id: string;
  instrument_id: string;
  instrument_type: string;
  local_currency: string;
  trade_date_qty: number;
  settled_qty: number;
  unsettled_buy_qty: number;
  unsettled_sell_qty: number;
  carrying_value: number;
  status: string;
}

interface CashBalanceItem {
  cash_account_id: string;
  currency: string;
  cash_category: string;
  balance: number;
}

export const AccountingLedgerPage: React.FC<{ portfolioId: string }> = ({ portfolioId }) => {
  const [overview, setOverview] = useState<AccountingOverview | null>(null);
  const [positions, setPositions] = useState<PositionItem[]>([]);
  const [cashBalances, setCashBalances] = useState<CashBalanceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const pid = portfolioId || 'PORT_INST_01';
    const loadAccounting = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, posRes, cshRes] = await Promise.all([
          fetch(`/api/v1/accounting/overview/${encodeURIComponent(pid)}`),
          fetch(`/api/v1/accounting/positions/${encodeURIComponent(pid)}`),
          fetch(`/api/v1/accounting/cash/${encodeURIComponent(pid)}`),
        ]);
        if (!ovRes.ok || !posRes.ok || !cshRes.ok) {
          throw new Error('Failed to load authoritative accounting ledger');
        }
        const [ovData, posData, cshData] = await Promise.all([
          ovRes.json(),
          posRes.json(),
          cshRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setPositions(Array.isArray(posData) ? posData : []);
          setCashBalances(Array.isArray(cshData) ? cshData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch accounting records');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadAccounting();
    return () => {
      active = false;
    };
  }, [portfolioId]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <Wallet className="h-6 w-6 text-emerald-400" aria-hidden="true" />
          Accounting, Positions &amp; Settlement Ledger (M08)
        </h1>
        <p className="text-sm text-slate-400">
          Trade-date vs settlement-date positions, segregated available/unsettled/restricted cash, FIFO accounting lots, realized P&amp;L, NAV, collateral, and derivative contracts.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading authoritative accounting ledger...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Latest Portfolio NAV</span>
                <Landmark className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-slate-100">
                {overview?.latest_nav !== null && overview?.latest_nav !== undefined
                  ? `$${overview.latest_nav.toLocaleString(undefined, { minimumFractionDigits: 2 })}`
                  : 'Missing'}
              </div>
              <p className="mt-1 text-xs text-slate-500">Auditable NAV snapshot</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Positions / Trades</span>
                <ArrowLeftRight className="h-4 w-4 text-sky-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.positions_count ?? 0} / {overview?.trades_count ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Authoritative book-of-record</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Realized P&amp;L (FIFO)</span>
                <FileSpreadsheet className="h-4 w-4 text-violet-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-slate-100">
                ${(overview?.total_realized_pnl ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2 })}
              </div>
              <p className="mt-1 text-xs text-slate-500">Lot-matched disposals</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Derivative / OTC Contracts</span>
                <Layers className="h-4 w-4 text-amber-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.derivatives_count ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Notional vs MtM separated</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Trade-Date vs Settled Positions</h2>
                <span className="text-xs text-slate-400">{positions.length} positions</span>
              </div>
              {positions.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No authoritative positions recorded.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Instrument</th>
                        <th className="px-4 py-3">Trade-Date Qty</th>
                        <th className="px-4 py-3">Settled Qty</th>
                        <th className="px-4 py-3">Unsettled</th>
                        <th className="px-4 py-3">Carrying Value</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {positions.map((p) => (
                        <tr key={p.position_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{p.instrument_id}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-300">{p.trade_date_qty}</td>
                          <td className="px-4 py-3 tabular-nums text-emerald-300">{p.settled_qty}</td>
                          <td className="px-4 py-3 tabular-nums text-amber-300">
                            +{p.unsettled_buy_qty} / -{p.unsettled_sell_qty}
                          </td>
                          <td className="px-4 py-3 tabular-nums text-slate-300">
                            {p.local_currency} {p.carrying_value.toLocaleString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Segregated Cash Balances</h2>
                <span className="text-xs text-slate-400">{cashBalances.length} buckets</span>
              </div>
              {cashBalances.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No segregated cash balances recorded.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Account ID</th>
                        <th className="px-4 py-3">Category</th>
                        <th className="px-4 py-3">Currency</th>
                        <th className="px-4 py-3">Balance</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {cashBalances.map((c) => (
                        <tr key={c.cash_account_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-mono text-xs text-slate-300">{c.cash_account_id}</td>
                          <td className="px-4 py-3 text-slate-200">{c.cash_category}</td>
                          <td className="px-4 py-3 text-slate-400">{c.currency}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-200">
                            {c.balance.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
