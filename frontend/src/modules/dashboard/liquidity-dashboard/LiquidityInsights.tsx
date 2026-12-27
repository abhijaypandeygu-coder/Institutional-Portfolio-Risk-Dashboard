import React, { useEffect, useState } from 'react';
import { CurrentQuoteItem, OrderBookDepthLadder, PortfolioLiquidityDashboardResponse } from '../../../types/dashboard';
import { DepthPoint, MarketContext, money, simulated, sourceAge, tierDistribution } from '../../../utils/liquidityAnalytics';

export function LiquidityDistribution({ data }: { data: PortfolioLiquidityDashboardResponse | null }) {
  if (!data) return null;
  const rows = tierDistribution(data.holdings);
  const labels: Record<string, string> = { TIER_1_HIGH: 'Tier 1 · High liquidity', TIER_2_MODERATE: 'Tier 2 · Moderate liquidity', TIER_3_LOW: 'Tier 3 · Low liquidity', TIER_4_ILLIQUID: 'Tier 4 · Illiquid', UNCLASSIFIED: 'Unclassified holdings' };
  const colors = ['bg-positive', 'bg-brand', 'bg-warning', 'bg-negative', 'bg-muted'];
  const total = rows.reduce((s, r) => s + r.weight, 0);
  return <section aria-labelledby="liquidity-distribution-heading" className="rounded-xl border border-line bg-surface p-5 space-y-4">
    <h2 id="liquidity-distribution-heading" className="text-lg font-semibold text-ink">Portfolio liquidity distribution</h2>
    <p className="text-xs text-muted">Value weights · {data.weight_basis || 'Weight basis unavailable'} · denominator {money(data.total_nav, data.reporting_currency)}</p>
    {rows.map((r, i) => <div key={r.tier} className="space-y-1">
      <div className="flex justify-between text-sm"><span>{labels[r.tier]}</span><strong className="tabular-nums">{r.weight.toFixed(2)}%</strong></div>
      <div role="img" aria-label={`${labels[r.tier]}: ${r.weight.toFixed(2)} percent`} className="h-2 overflow-hidden rounded bg-subtle"><div className={`h-full ${colors[i]}`} style={{ width: `${Math.min(100, Math.max(0, r.weight))}%` }} /></div>
    </div>)}
    {data.weight_basis === 'Portfolio NAV' && total < 99.99 && <p className="text-xs text-muted">NAV outside displayed holdings: {(100 - total).toFixed(2)}% (not assigned a liquidity tier).</p>}
    {total > 100.01 && <p className="text-xs text-muted">Gross exposure totals {total.toFixed(2)}% of NAV; long/short leverage can exceed 100%. Bars are capped visually at 100%.</p>}
    {data.holdings.length === 0 && <p className="text-sm text-muted">No recorded holdings available.</p>}
  </section>;
}

export function MarketDataStatus({ quote, ladder, connected, streaming, context }: { quote: CurrentQuoteItem | null; ladder: OrderBookDepthLadder | null; connected: boolean; streaming: boolean; context: MarketContext | null }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id); }, []);
  const sourceTime = quote?.source_timestamp;
  const generated = simulated(quote) || simulated(ladder);
  return <section aria-label="Market session and data freshness" className="rounded-xl border border-line bg-surface p-5 space-y-3">
    <h3 className="font-semibold">Market session &amp; data freshness</h3>
    <dl className="grid grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
      <div><dt className="text-muted">Feed connection</dt><dd>{connected ? 'Connected' : 'Disconnected'} · {streaming ? 'Provider stream' : 'Snapshot view'}</dd></div>
      <div><dt className="text-muted">Exchange session</dt><dd>{context?.session_status.replace(/_/g, ' ').toLowerCase() || 'Unknown'}</dd></div>
      <div><dt className="text-muted">Quote source age</dt><dd>{simulated(quote) ? 'Unavailable · estimated quote' : sourceAge(sourceTime, now)}</dd></div>
      <div><dt className="text-muted">Last source market update</dt><dd>{sourceTime && !simulated(quote) ? new Date(sourceTime).toLocaleString() : 'Unavailable'}</dd></div>
      <div><dt className="text-muted">Data quality / provenance</dt><dd>{generated ? 'Contains simulated / estimated depth' : ladder?.quality_status || quote?.source_kind || 'Unverified'}</dd></div>
      <div><dt className="text-muted">Instrument session</dt><dd>{context ? `${context.exchange} · ${context.regular_hours} · ${context.timezone}` : 'Calendar unavailable'}</dd></div>
    </dl>
    <p className="text-xs text-muted">{quote?.timestamp_basis || 'Quote timestamp basis unavailable'}. {context?.calendar_basis || 'Exchange schedule unavailable'}. Connection status does not establish market-open status or quote freshness.</p>
  </section>;
}

function compactAxisValue(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 10_000) return `${(n / 1_000).toFixed(0)}k`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`;
  return n.toFixed(0);
}

export function DepthHistoryChart({ points, levels, currency }: { points: DepthPoint[]; levels: number; currency: string }) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);
  const rawMax = Math.max(1, ...points.flatMap(p => [p.bid, p.ask]));
  const yMax = rawMax * 1.15;
  const first = Date.parse(points[0]?.timestamp || '') || 0;
  const lastPoint = points.length > 0 ? points[points.length - 1] : undefined;
  const span = Math.max(1, (Date.parse(lastPoint?.timestamp || '') || first) - first);
  const x = (p: DepthPoint) => 68 + ((Date.parse(p.timestamp) - first) / span) * 592;
  const y = (n: number) => 192 - (n / yMax) * 162;

  const latest = lastPoint;
  const imb = latest && (latest.bid + latest.ask) > 0
    ? ((latest.bid - latest.ask) / (latest.bid + latest.ask)) * 100
    : null;
  const activePoint = hoveredIdx !== null && points[hoveredIdx] ? points[hoveredIdx] : null;
  const activeX = activePoint ? x(activePoint) : 0;

  return <section aria-labelledby="depth-history-heading" className="rounded-xl border border-line bg-surface p-5 space-y-3">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h3 id="depth-history-heading" className="font-semibold">Bid and ask depth history</h3>
        <p className="text-xs text-muted">Top {levels} levels · notional in {currency} · recorded snapshots and provider updates observed in this session. Simulated depth is excluded.</p>
      </div>
      {latest && (
        <div className="flex flex-wrap items-center gap-4 text-xs tabular-nums">
          <div><span className="text-muted">Latest Bid: </span><strong className="text-brand">{money(latest.bid, currency)}</strong></div>
          <div><span className="text-muted">Latest Ask: </span><strong className="text-negative">{money(latest.ask, currency)}</strong></div>
          {imb !== null && (
            <div><span className="text-muted">Notional Imbalance: </span><strong className={imb >= 0 ? 'text-positive' : 'text-negative'}>{imb >= 0 ? '+' : ''}{imb.toFixed(1)}%</strong></div>
          )}
        </div>
      )}
    </div>
    {points.length < 2 ? <p className="py-8 text-sm text-muted">{points.length ? 'One observed snapshot. Waiting for another distinct source update.' : 'No recorded depth history available for this instrument and level selection.'}</p> : <>
      <div className="flex items-center justify-between gap-4 text-xs">
        <div className="flex gap-5">
          <span className="inline-flex items-center gap-1.5 text-brand font-medium"><span className="w-2.5 h-0.5 bg-brand inline-block rounded" /> Bid notional</span>
          <span className="inline-flex items-center gap-1.5 text-negative font-medium"><span className="w-2.5 h-0.5 bg-negative inline-block rounded" /> Ask notional</span>
        </div>
        {activePoint && (
          <div className="text-muted tabular-nums">
            {new Date(activePoint.timestamp).toLocaleTimeString()} · Bid <strong className="text-brand">{money(activePoint.bid, currency)}</strong> · Ask <strong className="text-negative">{money(activePoint.ask, currency)}</strong>
          </div>
        )}
      </div>
      <svg viewBox="0 0 710 232" className="w-full select-none" role="img" aria-label={`Bid and ask notional depth history, ${points.length} observations in ${currency}`} onMouseLeave={() => setHoveredIdx(null)}>
        <defs>
          <linearGradient id="bidDepthFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--color-brand, #007aff)" stopOpacity="0.16" />
            <stop offset="100%" stopColor="var(--color-brand, #007aff)" stopOpacity="0.01" />
          </linearGradient>
          <linearGradient id="askDepthFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--color-negative, #d92d20)" stopOpacity="0.12" />
            <stop offset="100%" stopColor="var(--color-negative, #d92d20)" stopOpacity="0.01" />
          </linearGradient>
        </defs>
        {[0, 0.25, 0.5, 0.75, 1].map(t => (
          <g key={t}>
            <line x1="68" x2="660" y1={y(yMax * t)} y2={y(yMax * t)} stroke="currentColor" opacity={t === 0 ? 0.25 : 0.12} strokeDasharray={t === 0 ? undefined : '3 3'} />
            <text x="60" y={y(yMax * t) + 4} textAnchor="end" fontSize="11" fill="currentColor" opacity="0.65">{compactAxisValue(yMax * t)}</text>
          </g>
        ))}
        <polygon fill="url(#bidDepthFill)" points={`68,192 ${points.map(p => `${x(p)},${y(p.bid)}`).join(' ')} ${x(lastPoint!)},192`} />
        <polygon fill="url(#askDepthFill)" points={`68,192 ${points.map(p => `${x(p)},${y(p.ask)}`).join(' ')} ${x(lastPoint!)},192`} />
        <polyline fill="none" stroke="var(--color-brand, #007aff)" strokeWidth="2.25" strokeLinejoin="round" points={points.map(p => `${x(p)},${y(p.bid)}`).join(' ')} />
        <polyline fill="none" stroke="var(--color-negative, #d92d20)" strokeWidth="2.25" strokeLinejoin="round" points={points.map(p => `${x(p)},${y(p.ask)}`).join(' ')} />
        {activePoint && <line x1={activeX} x2={activeX} y1="26" y2="192" stroke="currentColor" opacity="0.25" strokeDasharray="3 3" />}
        {points.map((p, idx) => (
          <g key={`${p.timestamp}-${idx}`} className="cursor-pointer" onMouseEnter={() => setHoveredIdx(idx)}>
            <circle cx={x(p)} cy={y(p.bid)} r={hoveredIdx === idx ? 5 : 3.5} fill="var(--color-brand, #007aff)" stroke="#ffffff" strokeWidth="1.5" />
            <circle cx={x(p)} cy={y(p.ask)} r={hoveredIdx === idx ? 5 : 3.5} fill="var(--color-negative, #d92d20)" stroke="#ffffff" strokeWidth="1.5" />
            <rect x={x(p) - 14} y="24" width="28" height="172" fill="transparent" />
          </g>
        ))}
        <text x="68" y="219" fontSize="11" fill="currentColor" opacity="0.7">{new Date(first).toLocaleString()}</text>
        <text x="660" y="219" textAnchor="end" fontSize="11" fill="currentColor" opacity="0.7">{new Date(lastPoint!.timestamp).toLocaleString()}</text>
      </svg>
    </>}
    <details className="text-xs"><summary className="cursor-pointer text-muted">Observed depth data ({points.length})</summary><div className="max-h-56 overflow-auto"><table className="w-full"><thead><tr><th>Source time</th><th>Bid notional</th><th>Ask notional</th></tr></thead><tbody>{points.map(p => <tr key={p.timestamp}><td>{new Date(p.timestamp).toLocaleString()}</td><td>{money(p.bid, currency)}</td><td>{money(p.ask, currency)}</td></tr>)}</tbody></table></div></details>
  </section>;
}
