import React, { useEffect, useState } from 'react';
import { Database, Globe, ShieldCheck, AlertTriangle, CheckCircle2, Clock, Lock, XCircle, RefreshCw } from 'lucide-react';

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
  SUPPORTED: { bg: 'bg-emerald-50 border-emerald-200', text: 'text-emerald-700', icon: <CheckCircle2 className="w-3.5 h-3.5" /> },
  PARTIALLY_SUPPORTED: { bg: 'bg-amber-50 border-amber-200', text: 'text-amber-700', icon: <AlertTriangle className="w-3.5 h-3.5" /> },
  STALE: { bg: 'bg-orange-50 border-orange-200', text: 'text-orange-700', icon: <Clock className="w-3.5 h-3.5" /> },
  DELAYED: { bg: 'bg-yellow-50 border-yellow-200', text: 'text-yellow-700', icon: <Clock className="w-3.5 h-3.5" /> },
  RESTRICTED: { bg: 'bg-purple-50 border-purple-200', text: 'text-purple-700', icon: <Lock className="w-3.5 h-3.5" /> },
  NOT_SUPPORTED: { bg: 'bg-slate-100 border-slate-200', text: 'text-slate-600', icon: <XCircle className="w-3.5 h-3.5" /> },
  NOT_AVAILABLE: { bg: 'bg-slate-100 border-slate-200', text: 'text-slate-600', icon: <XCircle className="w-3.5 h-3.5" /> },
  INVALID: { bg: 'bg-rose-50 border-rose-200', text: 'text-rose-700', icon: <XCircle className="w-3.5 h-3.5" /> },
};

export const DataCoveragePage: React.FC = () => {
  const [entries, setEntries] = useState<CoverageEntry[]>([]);
  const [summary, setSummary] = useState<CoverageSummary | null>(null);
  const [assetClassFilter, setAssetClassFilter] = useState<string>('');
  const [geographyFilter, setGeographyFilter] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [seeding, setSeeding] = useState<boolean>(false);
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

  const handleSeedDefaults = async () => {
    setSeeding(true);
    setError(null);
    try {
      const res = await fetch('/api/v1/data-coverage/seed-defaults', { method: 'POST' });
      if (!res.ok) {
        throw new Error('Failed to seed default coverage entries');
      }
      await loadCoverage();
    } catch (err: any) {
      setError(err?.message || 'Unable to seed coverage defaults');
    } finally {
      setSeeding(false);
    }
  };

  useEffect(() => {
    loadCoverage();
  }, [assetClassFilter, geographyFilter]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
            <Database className="w-5 h-5 text-cyan-600" />
            Unified Data Coverage & Multi-Asset Foundation
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            M01–M08 Asset Class × Geography × Dataset × Provider × Quality & License Matrix
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {summary && summary.total_entries === 0 && (
            <button
              type="button"
              onClick={handleSeedDefaults}
              disabled={seeding}
              className="inline-flex items-center gap-1.5 bg-cyan-600 hover:bg-cyan-700 disabled:opacity-50 text-white text-sm font-medium px-3 py-1.5 rounded-lg shadow-sm transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${seeding ? 'animate-spin' : ''}`} />
              {seeding ? 'Populating...' : 'Load Default Matrix'}
            </button>
          )}

          <select
            value={assetClassFilter}
            onChange={(e) => setAssetClassFilter(e.target.value)}
            className="bg-white border border-slate-300 rounded-lg px-3 py-1.5 text-sm text-slate-700 shadow-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
          >
            <option value="">All Asset Classes</option>
            {(summary?.asset_classes || []).map((ac) => (
              <option key={ac} value={ac}>{ac}</option>
            ))}
          </select>

          <select
            value={geographyFilter}
            onChange={(e) => setGeographyFilter(e.target.value)}
            className="bg-white border border-slate-300 rounded-lg px-3 py-1.5 text-sm text-slate-700 shadow-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
          >
            <option value="">All Geographies</option>
            {(summary?.geographies || []).map((geo) => (
              <option key={geo} value={geo}>{geo}</option>
            ))}
          </select>
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Total Coverage Rules</div>
            <div className="text-2xl font-semibold text-slate-900 mt-1">{summary.total_entries}</div>
          </div>
          <div className="bg-white border border-emerald-200 rounded-xl p-3.5 shadow-sm">
            <div className="text-xs font-medium text-emerald-700">Supported</div>
            <div className="text-2xl font-semibold text-emerald-600 mt-1">{summary.supported_count}</div>
          </div>
          <div className="bg-white border border-amber-200 rounded-xl p-3.5 shadow-sm">
            <div className="text-xs font-medium text-amber-700">Partial / Delayed</div>
            <div className="text-2xl font-semibold text-amber-600 mt-1">
              {summary.partially_supported_count + summary.delayed_count}
            </div>
          </div>
          <div className="bg-white border border-orange-200 rounded-xl p-3.5 shadow-sm">
            <div className="text-xs font-medium text-orange-700">Stale</div>
            <div className="text-2xl font-semibold text-orange-600 mt-1">{summary.stale_count}</div>
          </div>
          <div className="bg-white border border-purple-200 rounded-xl p-3.5 shadow-sm">
            <div className="text-xs font-medium text-purple-700">Restricted</div>
            <div className="text-2xl font-semibold text-purple-600 mt-1">{summary.restricted_count}</div>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Unavailable / Invalid</div>
            <div className="text-2xl font-semibold text-slate-700 mt-1">
              {summary.not_available_count + summary.not_supported_count + summary.invalid_count}
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-700 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 text-xs uppercase tracking-wider">
              <tr>
                <th className="px-4 py-3 font-semibold">Asset Class</th>
                <th className="px-4 py-3 font-semibold">Geography</th>
                <th className="px-4 py-3 font-semibold">Dataset</th>
                <th className="px-4 py-3 font-semibold">Provider</th>
                <th className="px-4 py-3 font-semibold">Coverage Status</th>
                <th className="px-4 py-3 font-semibold">License</th>
                <th className="px-4 py-3 font-semibold">Frequency</th>
                <th className="px-4 py-3 font-semibold">History</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                    Loading coverage matrix...
                  </td>
                </tr>
              ) : entries.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                    No data coverage entries registered yet. Click{' '}
                    <button
                      type="button"
                      onClick={handleSeedDefaults}
                      disabled={seeding}
                      className="text-cyan-700 font-medium underline hover:text-cyan-800"
                    >
                      Load Default Matrix
                    </button>{' '}
                    or post to <code className="text-cyan-700 bg-cyan-50 px-1.5 py-0.5 rounded">/api/v1/data-coverage/entries</code>.
                  </td>
                </tr>
              ) : (
                entries.map((row) => {
                  const badge = STATUS_BADGE[row.coverage_status] || STATUS_BADGE.NOT_AVAILABLE;
                  return (
                    <tr key={row.coverage_id} className="hover:bg-slate-50 transition-colors">
                      <td className="px-4 py-3 font-medium text-slate-900">{row.asset_class}</td>
                      <td className="px-4 py-3 text-slate-700 flex items-center gap-1.5">
                        <Globe className="w-3.5 h-3.5 text-slate-400" />
                        {row.geography}{row.market_venue ? ` (${row.market_venue})` : ''}
                      </td>
                      <td className="px-4 py-3 text-slate-700 font-mono text-xs">{row.dataset_name}</td>
                      <td className="px-4 py-3 text-slate-800 font-medium">
                        {row.provider_code}
                        {row.is_authoritative_provider && (
                          <span className="ml-2 inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] bg-cyan-50 text-cyan-700 border border-cyan-200">
                            <ShieldCheck className="w-3 h-3" /> Auth
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${badge.bg} ${badge.text}`}>
                          {badge.icon}
                          {row.coverage_status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-600 text-xs">{row.license_status}</td>
                      <td className="px-4 py-3 text-slate-600 text-xs">{row.update_frequency}</td>
                      <td className="px-4 py-3 text-xs font-medium">
                        {row.historical_coverage_available ? (
                          <span className="text-emerald-700">Historical + Current</span>
                        ) : (
                          <span className="text-amber-700">Current Only</span>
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
