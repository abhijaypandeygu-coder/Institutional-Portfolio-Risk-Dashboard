import React, { useEffect, useState } from 'react';
import { BarChart3, GitBranch, Layers, Compass, RefreshCw } from 'lucide-react';

interface FactorBenchmarkPageProps {
  portfolioId: string;
}

export const FactorBenchmarkPage: React.FC<FactorBenchmarkPageProps> = ({ portfolioId }) => {
  const [benchmarks, setBenchmarks] = useState<any[]>([]);
  const [attributions, setAttributions] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [bmkRes, attrRes] = await Promise.all([
          fetch('/api/v1/benchmarks'),
          fetch(`/api/v1/analytics/attribution?portfolio_id=${encodeURIComponent(portfolioId)}`),
        ]);
        if (!bmkRes.ok || !attrRes.ok) {
          throw new Error('Failed to load benchmark and attribution analytics');
        }
        if (active) {
          setBenchmarks(await bmkRes.json());
          setAttributions(await attrRes.json());
        }
      } catch (err: any) {
        if (active) setError(err?.message || 'Unable to load analytics');
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [portfolioId]);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <BarChart3 className="w-5 h-5 text-cyan-400" />
          Factor Models, Benchmark Analytics & Attribution
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          M10 & M13 Custom Benchmarks, Look-Through Exposures, Tracking Error & Brinson/Carino Attribution
        </p>
      </div>

      {error && (
        <div className="bg-rose-500/10 border border-rose-500/30 text-rose-300 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-400 py-8 text-center">Loading factor & benchmark analytics...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Benchmark Registry */}
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <Compass className="w-4 h-4 text-cyan-400" />
              M10 Benchmark Registry
            </h3>
            {benchmarks.length === 0 ? (
              <p className="text-xs text-slate-400">
                No benchmarks registered yet. Use <code className="text-cyan-400">/api/v1/benchmarks/custom</code> to construct one.
              </p>
            ) : (
              <div className="space-y-2 text-xs">
                {benchmarks.map((b) => (
                  <div key={b.benchmark_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 flex justify-between items-center">
                    <div>
                      <div className="font-medium text-white">{b.index_code} — {b.index_name}</div>
                      <div className="text-slate-400 mt-0.5">
                        {b.index_provider} · {b.weighting_methodology} · {b.rebalancing_frequency} · {b.currency}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300">
                      {b.geography}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Performance Attribution Runs */}
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <GitBranch className="w-4 h-4 text-emerald-400" />
              M10 Brinson & Carino Attribution Runs
            </h3>
            {attributions.length === 0 ? (
              <p className="text-xs text-slate-400">
                No attribution runs recorded for this portfolio yet.
              </p>
            ) : (
              <div className="space-y-2 text-xs">
                {attributions.map((a) => (
                  <div key={a.attribution_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 space-y-1.5">
                    <div className="flex justify-between">
                      <span className="font-medium text-white">
                        {a.methodology} ({a.linking_methodology})
                      </span>
                      <span className="text-cyan-300 font-mono">
                        Active: {(Number(a.active_return) * 100).toFixed(2)}%
                      </span>
                    </div>
                    <div className="grid grid-cols-4 gap-2 text-slate-300">
                      <div>Alloc: {(Number(a.allocation_effect) * 100).toFixed(2)}%</div>
                      <div>Select: {(Number(a.selection_effect) * 100).toFixed(2)}%</div>
                      <div>Interact: {(Number(a.interaction_effect) * 100).toFixed(2)}%</div>
                      <div>Residual: {(Number(a.attribution_residual) * 100).toFixed(4)}%</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Capabilities & Transparency Card */}
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-2 lg:col-span-2">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <Layers className="w-4 h-4 text-amber-400" />
              Methodology & Convention Transparency
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs text-slate-300">
              <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-3">
                <div className="font-medium text-white flex items-center gap-1.5">
                  <RefreshCw className="w-3.5 h-3.5 text-cyan-400" /> Look-Through Coverage
                </div>
                <p className="text-slate-400 mt-1">
                  Recursive ETF/fund expansion prevents double-counting, detects cycles, and isolates incomplete holdings as residual unclassified exposure.
                </p>
              </div>
              <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-3">
                <div className="font-medium text-white">Ex-Ante vs Ex-Post TE</div>
                <p className="text-slate-400 mt-1">
                  Ex-post tracking error uses realized active returns; ex-ante uses covariance-based w_a^T Σ w_a with Euler active risk decomposition.
                </p>
              </div>
              <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-3">
                <div className="font-medium text-white">Attribution Linking</div>
                <p className="text-slate-400 mt-1">
                  BHB and Brinson-Fachler conventions are strictly separated; multi-period cumulative active returns use Carino linking with explicit residuals.
                </p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
