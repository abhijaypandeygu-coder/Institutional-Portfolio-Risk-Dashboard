import React, { useEffect, useState } from 'react';
import { BadgeCheck, AlertTriangle, ShieldAlert, Layers, FileCheck2 } from 'lucide-react';

interface IpvOverview {
  registered_price_sources: number;
  ipv_checks_total: number;
  ipv_exceptions: number;
  open_price_anomalies: number;
  pending_overrides: number;
  level3_valuations: number;
}

interface PriceSourceItem {
  source_code: string;
  provider_name: string;
  source_type: string;
  independence_class: string;
  upstream_dependency: string | null;
  priority_rank: number;
  approval_status: string;
}

interface OverrideItem {
  override_id: string;
  instrument_id: string;
  currency: string;
  original_price: number;
  proposed_price: number;
  requester_id: string;
  approver_id: string | null;
  status: string;
}

export const IndependentValuationPage: React.FC = () => {
  const [overview, setOverview] = useState<IpvOverview | null>(null);
  const [sources, setSources] = useState<PriceSourceItem[]>([]);
  const [overrides, setOverrides] = useState<OverrideItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadIpv = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, srcRes, ovrRes] = await Promise.all([
          fetch('/api/v1/valuation/controls/overview'),
          fetch('/api/v1/valuation/controls/price-sources'),
          fetch('/api/v1/valuation/controls/overrides'),
        ]);
        if (!ovRes.ok || !srcRes.ok || !ovrRes.ok) {
          throw new Error('Failed to load independent valuation controls');
        }
        const [ovData, srcData, ovrData] = await Promise.all([
          ovRes.json(),
          srcRes.json(),
          ovrRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setSources(Array.isArray(srcData) ? srcData : []);
          setOverrides(Array.isArray(ovrData) ? ovrData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch IPV telemetry');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadIpv();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <BadgeCheck className="h-6 w-6 text-sky-400" aria-hidden="true" />
          Independent Valuation &amp; Price Controls (M09 IPV)
        </h1>
        <p className="text-sm text-slate-400">
          Price source independence, fair-value input hierarchy (Level 1/2/3), tolerance checks, outlier &amp; stale-price detection, and SOD-governed price overrides.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading independent valuation controls...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Price Sources / IPV Checks</span>
                <FileCheck2 className="h-4 w-4 text-sky-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.registered_price_sources ?? 0} / {overview?.ipv_checks_total ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Independence-classified feeds</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>IPV Exceptions / Anomalies</span>
                <AlertTriangle className="h-4 w-4 text-amber-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.ipv_exceptions ?? 0} / {overview?.open_price_anomalies ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Tolerance &amp; outlier/stale flags</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Pending Overrides</span>
                <ShieldAlert className="h-4 w-4 text-rose-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.pending_overrides ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Awaiting independent approval</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Level 3 Valuations</span>
                <Layers className="h-4 w-4 text-violet-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.level3_valuations ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Significant unobservable inputs</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Price Source Independence Registry</h2>
                <span className="text-xs text-slate-400">{sources.length} sources</span>
              </div>
              {sources.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No price sources registered yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Source</th>
                        <th className="px-4 py-3">Type</th>
                        <th className="px-4 py-3">Independence</th>
                        <th className="px-4 py-3">Upstream</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {sources.map((s) => (
                        <tr key={s.source_code} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{s.source_code}</td>
                          <td className="px-4 py-3 text-slate-300">{s.source_type}</td>
                          <td className="px-4 py-3 text-slate-300">{s.independence_class}</td>
                          <td className="px-4 py-3 text-slate-400">{s.upstream_dependency ?? 'None'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Governed Price Overrides</h2>
                <span className="text-xs text-slate-400">{overrides.length} requests</span>
              </div>
              {overrides.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No price overrides requested.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Instrument</th>
                        <th className="px-4 py-3">Original</th>
                        <th className="px-4 py-3">Proposed</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {overrides.map((o) => (
                        <tr key={o.override_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{o.instrument_id}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-400">
                            {o.currency} {o.original_price}
                          </td>
                          <td className="px-4 py-3 tabular-nums text-slate-200">
                            {o.currency} {o.proposed_price}
                          </td>
                          <td className="px-4 py-3 text-slate-300">{o.status}</td>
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
