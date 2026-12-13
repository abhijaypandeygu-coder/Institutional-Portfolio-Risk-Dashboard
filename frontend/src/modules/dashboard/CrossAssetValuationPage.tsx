import React, { useEffect, useState } from 'react';
import { Coins, ShieldAlert, CheckCircle2, Layers } from 'lucide-react';

export const CrossAssetValuationPage: React.FC = () => {
  const [models, setModels] = useState<any[]>([]);
  const [exceptions, setExceptions] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [modRes, excRes] = await Promise.all([
          fetch('/api/v1/valuation/models'),
          fetch('/api/v1/valuation/ipv/exceptions'),
        ]);
        if (!modRes.ok || !excRes.ok) {
          throw new Error('Failed to load cross-asset valuation registry');
        }
        if (active) {
          setModels(await modRes.json());
          setExceptions(await excRes.json());
        }
      } catch (err: any) {
        if (active) setError(err?.message || 'Unable to load valuation data');
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <Coins className="w-5 h-5 text-cyan-400" />
          M09 Cross-Asset Pricing, Valuation & Fair-Value Controls
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Yield Curves, Fixed Income, Options & Implied Vol, FX Forwards/Swaps, Credit/Inflation/Commodities & IPV
        </p>
      </div>

      {error && (
        <div className="bg-rose-500/10 border border-rose-500/30 text-rose-300 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-400 py-8 text-center">Loading valuation models & IPV status...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <Layers className="w-4 h-4 text-cyan-400" />
              Valuation Model Registry
            </h3>
            {models.length === 0 ? (
              <p className="text-xs text-slate-400">
                No valuation models registered yet. Use <code className="text-cyan-400">/api/v1/valuation/models</code> to register models.
              </p>
            ) : (
              <div className="space-y-2 text-xs">
                {models.map((m) => (
                  <div key={m.model_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 flex justify-between items-center">
                    <div>
                      <div className="font-medium text-white">{m.model_code} — {m.model_name}</div>
                      <div className="text-slate-400 mt-0.5">{(m.supported_asset_classes || []).join(', ')}</div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300">
                      v{m.model_version} ({m.approval_status})
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              {exceptions.length > 0 ? (
                <ShieldAlert className="w-4 h-4 text-rose-400" />
              ) : (
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              )}
              Independent Price Verification (IPV) Exceptions
            </h3>
            {exceptions.length === 0 ? (
              <p className="text-xs text-emerald-300">No open IPV price-tolerance exceptions.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {exceptions.map((e) => (
                  <div key={e.ipv_id} className="bg-slate-950/60 border border-rose-500/30 rounded-lg p-3 space-y-1">
                    <div className="flex justify-between">
                      <span className="font-medium text-white">{e.instrument_id} ({e.currency})</span>
                      <span className="text-rose-400 font-mono">Diff: {e.rel_difference_pct}%</span>
                    </div>
                    <div className="text-slate-400">
                      Primary ({e.primary_source}): {e.primary_price} vs Independent ({e.independent_source}): {e.independent_price}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
