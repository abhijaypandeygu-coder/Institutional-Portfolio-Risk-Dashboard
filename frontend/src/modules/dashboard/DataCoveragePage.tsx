import React, { useEffect, useState } from 'react';
import { Database, Globe, ShieldCheck, AlertTriangle, CheckCircle2, Clock, Lock, XCircle } from 'lucide-react';

export interface CoverageEntry {
  coverage_id: string;
  asset_class: string;
  geography: string;
  market_venue?: string;
  instrument_id?: string;
  currency?: string;
  dataset_name: string;
  provider_code: string;
  coverage_status: string;
  quality_status: string;
  license_status: string;
  update_frequency: string;
  delay_seconds: number;
  historical_coverage_available: boolean;
  current_coverage_available: boolean;
  supported_fields: string[];
  unsupported_fields: string[];
  is_authoritative_provider: boolean;
}

export interface CoverageSummary {
  total_entries: number;
  supported_count: number;
  partially_supported_count: number;
  not_supported_count: number;
  not_available_count: number;
  stale_count: number;
  delayed_count: number;
  restricted_count: number;
  invalid_count: number;
  asset_classes: string[];
  geographies: string[];
  providers: string[];
}

const STATUS_BADGE: Record<string, { bg: string; text: string; icon: React.ReactNode }> = {
  SUPPORTED: { bg: 'bg-emerald-500/15 border-emerald-500/30', text: 'text-emerald-400', icon: <CheckCircle2 className="w-3.5 h-3.5" /> },
  PARTIALLY_SUPPORTED: { bg: 'bg-amber-500/15 border-amber-500/30', text: 'text-amber-400', icon: <AlertTriangle className="w-3.5 h-3.5" /> },
  STALE: { bg: 'bg-orange-500/15 border-orange-500/30', text: 'text-orange-400', icon: <Clock className="w-3.5 h-3.5" /> },
  DELAYED: { bg: 'bg-yellow-500/15 border-yellow-500/30', text: 'text-yellow-400', icon: <Clock className="w-3.5 h-3.5" /> },
  RESTRICTED: { bg: 'bg-purple-500/15 border-purple-500/30', text: 'text-purple-400', icon: <Lock className="w-3.5 h-3.5" /> },
  NOT_SUPPORTED: { bg: 'bg-slate-500/15 border-slate-500/30', text: 'text-slate-400', icon: <XCircle className="w-3.5 h-3.5" /> },
  NOT_AVAILABLE: { bg: 'bg-slate-600/15 border-slate-600/30', text: 'text-slate-400', icon: <XCircle className="w-3.5 h-3.5" /> },
  INVALID: { bg: 'bg-rose-500/15 border-rose-500/30', text: 'text-rose-400', icon: <XCircle className="w-3.5 h-3.5" /> },
};

export const DataCoveragePage: React.FC = () => {
  const [entries, setEntries] = useState<CoverageEntry[]>([]);
  const [summary, setSummary] = useState<CoverageSummary | null>(null);
  const [assetClassFilter, setAssetClassFilter] = useState<string>('');
  const [geographyFilter, setGeographyFilter] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadCoverage = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (assetClassFilter) params.set('asset_class', assetClassFilter);
      if (geographyFilter) params.set('geography', geographyFilter);

      const [matrixRes, summaryRes] = await Promise.all([
        fetch(`/api/v1/data-coverage/matrix?${params.toString()}`),
        fetch('/api/v1/data-coverage/summary'),
      ]);
      if (!matrixRes.ok || !summaryRes.ok) {
        throw new Error('Failed to load data coverage registry');
      }
      setEntries(await matrixRes.json());
      setSummary(await summaryRes.json());
    } catch (err: any) {
      setError(err?.message || 'Unable to load coverage matrix');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCoverage();
  }, [assetClassFilter, geographyFilter]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-white flex items-center gap-2">
            <Database className="w-5 h-5 text-cyan-400" />
            Unified Data Coverage & Multi-Asset Foundation
          </h2>
          <p className="text-sm text-slate-400 mt-1">
            M01–M08 Asset Class × Geography × Dataset × Provider × Quality & License Matrix
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={assetClassFilter}
            onChange={(e) => setAssetClassFilter(e.target.value)}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-sm text-slate-200"
          >
            <option value="">All Asset Classes</option>
            {(summary?.asset_classes || []).map((ac) => (
              <option key={ac} value={ac}>{ac}</option>
            ))}
          </select>

          <select
            value={geographyFilter}
            onChange={(e) => setGeographyFilter(e.target.value)}
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-sm text-slate-200"
          >
            <option value="">All Geographies</option>
            {(summary?.geographies || []).map((geo) => (
              <option key={geo} value={geo}>{geo}</option>
            ))}
          </select>
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-3">
            <div className="text-xs text-slate-400">Total Coverage Rules</div>
            <div className="text-2xl font-semibold text-white mt-1">{summary.total_entries}</div>
          </div>
          <div className="bg-slate-900/70 border border-emerald-500/20 rounded-xl p-3">
            <div className="text-xs text-emerald-400">Supported</div>
            <div className="text-2xl font-semibold text-emerald-300 mt-1">{summary.supported_count}</div>
          </div>
          <div className="bg-slate-900/70 border border-amber-500/20 rounded-xl p-3">
            <div className="text-xs text-amber-400">Partial / Delayed</div>
            <div className="text-2xl font-semibold text-amber-300 mt-1">
              {summary.partially_supported_count + summary.delayed_count}
            </div>
          </div>
          <div className="bg-slate-900/70 border border-orange-500/20 rounded-xl p-3">
            <div className="text-xs text-orange-400">Stale</div>
            <div className="text-2xl font-semibold text-orange-300 mt-1">{summary.stale_count}</div>
          </div>
          <div className="bg-slate-900/70 border border-purple-500/20 rounded-xl p-3">
            <div className="text-xs text-purple-400">Restricted</div>
            <div className="text-2xl font-semibold text-purple-300 mt-1">{summary.restricted_count}</div>
          </div>
          <div className="bg-slate-900/70 border border-slate-700 rounded-xl p-3">
            <div className="text-xs text-slate-400">Unavailable / Invalid</div>
            <div className="text-2xl font-semibold text-slate-300 mt-1">
              {summary.not_available_count + summary.not_supported_count + summary.invalid_count}
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="bg-rose-500/10 border border-rose-500/30 text-rose-300 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      <div className="bg-slate-900/60 border border-slate-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-950/70 text-slate-400 text-xs uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3">Asset Class</th>
                <th className="px-4 py-3">Geography</th>
                <th className="px-4 py-3">Dataset</th>
                <th className="px-4 py-3">Provider</th>
                <th className="px-4 py-3">Coverage Status</th>
                <th className="px-4 py-3">License</th>
                <th className="px-4 py-3">Frequency</th>
                <th className="px-4 py-3">History</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    Loading coverage matrix...
                  </td>
                </tr>
              ) : entries.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-400">
                    No data coverage entries registered yet. Use <code className="text-cyan-400">/api/v1/data-coverage/entries</code> to register provider coverage.
                  </td>
                </tr>
              ) : (
                entries.map((row) => {
                  const badge = STATUS_BADGE[row.coverage_status] || STATUS_BADGE.NOT_AVAILABLE;
                  return (
                    <tr key={row.coverage_id} className="hover:bg-slate-800/30 transition-colors">
                      <td className="px-4 py-3 font-medium text-white">{row.asset_class}</td>
                      <td className="px-4 py-3 text-slate-300 flex items-center gap-1.5">
                        <Globe className="w-3.5 h-3.5 text-slate-500" />
                        {row.geography}{row.market_venue ? ` (${row.market_venue})` : ''}
                      </td>
                      <td className="px-4 py-3 text-slate-200">{row.dataset_name}</td>
                      <td className="px-4 py-3 text-slate-200">
                        {row.provider_code}
                        {row.is_authoritative_provider && (
                          <span className="ml-2 inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                            <ShieldCheck className="w-3 h-3" /> Auth
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs border ${badge.bg} ${badge.text}`}>
                          {badge.icon}
                          {row.coverage_status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-300 text-xs">{row.license_status}</td>
                      <td className="px-4 py-3 text-slate-300 text-xs">{row.update_frequency}</td>
                      <td className="px-4 py-3 text-xs">
                        {row.historical_coverage_available ? (
                          <span className="text-emerald-400">Historical + Current</span>
                        ) : (
                          <span className="text-amber-400">Current Only</span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
