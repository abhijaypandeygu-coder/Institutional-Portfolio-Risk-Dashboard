import { currentPortfolioValue } from '../utils/currentPortfolioValue';
import type { PortfolioLiquidityDashboardResponse } from '../types/dashboard';
import { PerformanceChart } from './performance/PerformanceChart';
import { CompanyLogo, StockSparkline } from './StockIdentity';
import React, { useEffect, useState } from 'react';
import { ArrowDownRight, ArrowUpRight, ArrowRight, Wallet, RefreshCw } from 'lucide-react';
import { useLiveRefresh } from '../hooks/useLiveRefresh';
import { cn } from '../utils/cn';
import type { PortfolioOverviewResponse, StandardMetricValue } from '../types/dashboard';

type Quote = { symbol: string; name: string; price: string; change: string; up: boolean; session?: string };
type MarketSession = { label: string; open: boolean; market: 'US' | 'India' | 'Other' };
type Holding = { position_shares?: number; instrument_id: string; symbol: string; sector?: string; position_notional: number; weight_pct: number };
type Range = '1D' | '1W' | '1M' | '3M' | '6M' | '1Y' | 'All';
type Props = {
  currentValuation: PortfolioLiquidityDashboardResponse | null;
  overview: PortfolioOverviewResponse | null;
  holdings: Holding[];
  quotes: Quote[];
  quotesPending?: boolean;
  portfolioId: string;
  holdingsPending: boolean;
  range: Range;
  onRange: (r: Range) => void;
  onInstrument: (s: string) => void;
  leftFooter?: React.ReactNode;
};

const panel = 'min-w-0 rounded-xl border border-line bg-surface shadow-sm';

function numeric(value: unknown): number | null {
  if (value === null || value === undefined || value === '' || (typeof value !== 'number' && typeof value !== 'string')) return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

function metric(m?: StandardMetricValue) {
  return m?.value_display || (numeric(m?.value) !== null ? Number(m!.value).toLocaleString() : 'Unavailable');
}

function marketSession(symbol: string, providerSession?: string): MarketSession {
  const india = /(^\^NSEI$|\.NS$|\.BO$|^NSE_|^BSE_)/i.test(symbol);
  const market = india ? 'India' : /^(\^?[A-Z][A-Z0-9.-]*$)/i.test(symbol) ? 'US' : 'Other';
  const session = String(providerSession || '').toUpperCase();
  if (session === 'REGULAR') return { label: 'Open · regular session', open: true, market };
  if (session === 'PRE' || session === 'POST') return { label: 'Open · extended session', open: true, market };
  if (market === 'Other') return { label: 'Session unavailable', open: false, market };
  const timezone = market === 'India' ? 'Asia/Kolkata' : 'America/New_York';
  const parts = new Intl.DateTimeFormat('en-US', { timeZone: timezone, weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(new Date());
  const weekday = parts.find(part => part.type === 'weekday')?.value || 'Sun';
  const hour = Number(parts.find(part => part.type === 'hour')?.value || 0);
  const minute = Number(parts.find(part => part.type === 'minute')?.value || 0);
  const minutes = hour * 60 + minute;
  const open = !['Sat', 'Sun'].includes(weekday) && (market === 'India' ? minutes >= 9 * 60 + 15 && minutes < 15 * 60 + 30 : minutes >= 9 * 60 + 30 && minutes < 16 * 60);
  return { label: open ? 'Open · regular session' : 'Closed · regular session', open, market };
}

function ExploreStocks({ onInstrument }: { onInstrument: (symbol: string) => void }) {
  const [symbols, setSymbols] = useState('SPY, QQQ, ^NSEI');
  const [query, setQuery] = useState(symbols);
  const [quotes, setQuotes] = useState<Quote[]>([]);
  const allParsed = [...new Set(symbols.split(',').map(s => s.trim().toUpperCase()).filter(Boolean))];
  const truncatedCount = Math.max(0, allParsed.length - 12);
  const normalized = allParsed.slice(0, 12);
  const normalizedKey = normalized.join(',');

  useEffect(() => {
    setQuotes([]);
  }, [normalizedKey]);

  const refresh = useLiveRefresh(`explore-quotes:${normalizedKey}`, async signal => {
    if (!normalized.length) { setQuotes([]); return; }
    const response = await fetch(`/api/v1/dashboard/liquidity/market-watch?symbols=${encodeURIComponent(normalizedKey)}`, { signal });
    if (!response.ok) throw new Error('Stock quotes are temporarily unavailable.');
    const result = await response.json();
    if (!Array.isArray(result)) throw new Error('The quote response could not be read.');
    if (!signal.aborted) {
      const seen = new Set<string>();
      const deduped = result.filter(q => {
        if (typeof q?.symbol !== 'string' || typeof q?.change !== 'string') return false;
        const key = q.symbol.toUpperCase();
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      });
      setQuotes(deduped);
    }
  }, 60000);

  const returnedSet = new Set(quotes.map(q => q.symbol.toUpperCase()));
  const missingSymbols = !refresh.running && !refresh.error ? normalized.filter(s => !returnedSet.has(s)) : [];

  return (
    <section className={cn(panel, 'p-6 space-y-4')} aria-labelledby="explore-stocks-heading">
      <div className="flex items-center justify-between gap-2">
        <h2 id="explore-stocks-heading" className="text-base font-semibold text-ink">Explore stocks</h2>
        <button type="button" onClick={refresh.refresh} disabled={refresh.running} className="inline-flex items-center gap-1 text-xs font-medium text-brand hover:underline">
          <RefreshCw className={cn('size-3', refresh.running && 'animate-spin')} />
          Refresh quotes
        </button>
      </div>
      <form className="flex gap-2" onSubmit={e => { e.preventDefault(); setSymbols(query); }}>
        <label className="sr-only" htmlFor="explore-symbols">Stock symbols</label>
        <input id="explore-symbols" value={query} onChange={e => setQuery(e.target.value)} placeholder="SPY, QQQ, ^NSEI" className="min-w-0 flex-1 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs text-ink" maxLength={160} />
        <button type="submit" className="rounded-lg bg-brand px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-brand-hover transition-colors">Track</button>
      </form>
      {truncatedCount > 0 && (
        <p className="text-[11px] text-muted">Showing first 12 symbols ({truncatedCount} additional omitted).</p>
      )}
      <div className="divide-y divide-line">
        {refresh.running && <p role="status" className="py-2 text-xs text-muted">Loading quotes…</p>}
        {refresh.error && (
          <p role="status" className="py-2 text-xs text-warning">
            {refresh.error}{quotes.length > 0 ? ' Showing previous quotes (may be stale).' : ''}
          </p>
        )}
        {quotes.map(q => {
          const pct = Number.parseFloat(q.change.replace(/[^0-9.+-]/g, ''));
          const hasPct = Number.isFinite(pct);
          const session = marketSession(q.symbol, q.session);
          return (
            <button type="button" key={q.symbol} onClick={() => onInstrument(q.symbol)} className="flex w-full items-center justify-between py-3 text-left text-xs hover:bg-canvas/70 rounded px-1 transition-colors">
              <span className="min-w-0">
                <span className="flex items-center gap-2 font-semibold text-ink"><CompanyLogo symbol={q.symbol} /><span className="truncate">{q.symbol}</span></span>
                <span className={cn('market-session-label mt-0.5', session.open ? 'market-session-label-open' : 'market-session-label-closed')}><span aria-hidden className="market-session-dot" />{session.label}</span>
              </span>
              <span className={cn('flex shrink-0 items-center font-semibold tabular-nums', !hasPct ? 'text-muted' : pct >= 0 ? 'text-positive' : 'text-negative')}>
                {hasPct ? (pct >= 0 ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />) : null}{q.change}
              </span>
            </button>
          );
        })}
        {missingSymbols.length > 0 && (
          <p className="py-2 text-xs text-muted">No quote returned for: {missingSymbols.join(', ')}</p>
        )}
        {!refresh.running && !refresh.error && !quotes.length && !missingSymbols.length && <p className="py-2 text-xs text-muted">No quotes found for these symbols.</p>}
      </div>
    </section>
  );
}

export function ExecutivePortfolioLayout({ currentValuation, overview, holdings, quotes, quotesPending = false, portfolioId, holdingsPending, range, onRange, onInstrument, leftFooter }: Props) {
  const currency = overview?.portfolio.base_currency || 'USD';
  const money = (value: unknown) => numeric(value) === null ? 'Unavailable' : new Intl.NumberFormat('en-US', { style: 'currency', currency, maximumFractionDigits: 2 }).format(Number(value));
  const headline = currentPortfolioValue(currentValuation);
  const held = new Set(holdings.filter(h => h.position_shares != null ? Number(h.position_shares) !== 0 : Math.abs(Number(h.position_notional)) > 0).map(h => h.symbol.toUpperCase()));
  const movers = quotes.filter(q => held.has(q.symbol.toUpperCase())).map(q => ({ ...q, pct: Number.parseFloat(q.change.replace(/[^0-9.+-]/g, '')) })).filter(q => Number.isFinite(q.pct)).sort((a, b) => b.pct - a.pct);
  const ranked = [...holdings].sort((a, b) => Math.abs(b.position_notional) - Math.abs(a.position_notional));
  const balanceMetrics: [string, StandardMetricValue | undefined][] = [['Total P&L', overview?.total_pnl], ['Unrealized P&L', overview?.unrealized_pnl], ['Realized P&L', overview?.realized_pnl]];
  const date = (d: string) => new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });

  return (
    <div className="grid min-w-0 grid-cols-1 gap-6 lg:grid-cols-12 items-start">
      {/* LEFT COLUMN (8 columns): Performance, Holdings, Transactions & Risk, Physical & Broker */}
      <div className="lg:col-span-8 space-y-6 min-w-0">
        <PerformanceChart headline={headline} portfolioId={portfolioId} overview={overview} range={range} onRange={onRange} />

        <section className={cn(panel, 'overflow-hidden')} aria-labelledby="holdings-heading">
          <div className="px-6 py-4 flex items-center justify-between border-b border-line">
            <h2 id="holdings-heading" className="text-base font-semibold text-ink">Holdings</h2>
            <span className="text-xs font-medium text-muted">{holdings.length} active {holdings.length === 1 ? 'position' : 'positions'}</span>
          </div>
          {!holdings.length ? (
            <p className="p-6 text-sm text-muted">{holdingsPending ? 'Loading portfolio holdings…' : 'No holdings returned for this portfolio.'}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <caption className="sr-only">Portfolio position values and weights</caption>
                <thead>
                  <tr className="bg-canvas/70 border-b border-line text-muted">
                    <th scope="col" className="px-6 py-3 font-medium">Asset</th>
                    <th scope="col" className="px-6 py-3 font-medium">1M Trend</th>
                    <th scope="col" className="px-6 py-3 font-medium text-right">Position value</th>
                    <th scope="col" className="px-6 py-3 font-medium text-right">Weight</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {ranked.map(h => (
                    <tr key={h.instrument_id || h.symbol} className="hover:bg-canvas/60 transition-colors">
                      <th scope="row" className="px-6 py-4 font-normal">
                        <button type="button" onClick={() => onInstrument(h.symbol)} className="flex items-center gap-3 text-left group">
                          <CompanyLogo symbol={h.symbol} />
                          <div>
                            <p className="text-sm font-semibold text-ink group-hover:text-brand">{h.symbol}</p>
                            <p className="text-xs text-muted">{h.sector || 'Portfolio holding'}</p>
                          </div>
                        </button>
                      </th>
                      <td className="px-6 py-4"><StockSparkline symbol={h.symbol} /></td>
                      <td className="whitespace-nowrap px-6 py-4 text-right text-sm font-semibold tabular-nums text-ink">{money(h.position_notional)}</td>
                      <td className="px-6 py-4 text-right font-medium tabular-nums text-secondary">{numeric(h.weight_pct) === null ? '—' : `${Number(h.weight_pct).toFixed(1)}%`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {leftFooter}
      </div>

      {/* RIGHT COLUMN (4 columns): Current holdings value, Market movers, Explore stocks */}
      <aside className="lg:col-span-4 space-y-6 min-w-0">
        <section aria-labelledby="balance-heading" className={cn(panel, 'p-6 space-y-4')}>
          <div className="flex items-start justify-between gap-2">
            <div>
              <h2 id="balance-heading" className="text-xs font-medium text-muted">{headline.label}</h2>
              <p className="mt-1 break-words text-2xl font-bold tabular-nums text-ink">{headline.display}</p>
              <p className="mt-0.5 text-xs text-muted">{currency} · selected local portfolio</p>
              {headline.note && <p className="mt-1 text-[11px] leading-relaxed text-muted">{headline.note}</p>}
            </div>
            <Wallet className="size-4 text-muted shrink-0 mt-0.5" />
          </div>
          <dl className="pt-4 border-t border-line space-y-2.5">
            {balanceMetrics.map(([label, m]) => (
              <div key={label} className="flex items-center justify-between text-xs">
                <dt className="text-muted">{label}</dt>
                <dd className={cn('font-semibold tabular-nums', numeric(m?.value) === null ? 'text-muted' : Number(m?.value) < 0 ? 'text-negative' : Number(m?.value) > 0 ? 'text-positive' : 'text-ink')}>{metric(m)}</dd>
              </div>
            ))}
          </dl>
          <div className="pt-3 border-t border-line flex items-center justify-between text-xs text-muted">
            <span>Valuation date</span>
            <span className="text-ink font-medium">
              {currentValuation?.as_of_date
                ? `Valued ${date(currentValuation.as_of_date)}`
                : overview?.total_nav?.as_of
                ? `Valued ${date(overview.total_nav.as_of)}`
                : 'Unavailable'}
            </span>
          </div>
        </section>

        <section className={cn(panel, 'overflow-hidden')} aria-labelledby="movers-heading">
          <div className="px-6 py-4 bg-gradient-to-b from-canvas/80 to-surface border-b border-line flex items-center justify-between">
            <h2 id="movers-heading" className="text-base font-semibold text-ink">Market movers</h2>
            <span className="text-xs text-muted">Quote change</span>
          </div>
          <div className="p-6 space-y-4">
            <div className="space-y-2.5">
              {movers.length ? movers.map(q => {
                const session = marketSession(q.symbol, q.session);
                return (
                  <button type="button" key={q.symbol} onClick={() => onInstrument(q.symbol)} className={cn('quote-session-row relative block w-full overflow-hidden rounded-lg bg-canvas border border-line p-3.5 text-left hover:bg-subtle', session.open && 'quote-session-row-open')}>
                    <span className="relative flex justify-between items-center gap-2 text-xs">
                      <span>
                        <span className="flex items-center gap-2 font-semibold text-ink"><CompanyLogo symbol={q.symbol} />{q.symbol}</span>
                        <span className={cn('market-session-label mt-0.5', session.open ? 'market-session-label-open' : 'market-session-label-closed')}><span aria-hidden className="market-session-dot" />{session.label}</span>
                      </span>
                      <span className={cn('flex items-center font-semibold text-sm tabular-nums', q.pct >= 0 ? 'text-positive' : 'text-negative')}>
                        {q.pct >= 0 ? <ArrowUpRight className="size-3.5" /> : <ArrowDownRight className="size-3.5" />}{q.change}
                      </span>
                    </span>
                  </button>
                );
              }) : <p className="text-sm text-muted">{quotesPending ? 'Loading market quotes…' : 'No market quotes available.'}</p>}
            </div>
            <button type="button" onClick={() => onInstrument(holdings[0]?.symbol || 'AAPL')} className="inline-flex items-center gap-1.5 text-xs font-semibold text-positive hover:underline">
              Open market analytics <ArrowRight className="size-3.5" />
            </button>
          </div>
        </section>

        <ExploreStocks onInstrument={onInstrument} />
      </aside>
    </div>
  );
}
