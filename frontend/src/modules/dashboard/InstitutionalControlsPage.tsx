import React, { useEffect, useState } from 'react';
import { Shield, AlertTriangle, Users, Sliders, Siren } from 'lucide-react';

interface ControlsOverview {
  active_controls: number;
  open_deficiencies: number;
  active_emergency_activations: number;
  owned_risk_limits: number;
  pending_limit_changes: number;
  controlled_configurations: number;
  pending_config_changes: number;
}

interface LimitOwnershipItem {
  limit_id: string;
  limit_name: string;
  portfolio_id: string;
  business_owner: string;
  risk_owner: string;
  escalation_owner: string;
  current_threshold: number;
  unit: string;
  status: string;
}

interface ControlledConfigItem {
  config_key: string;
  category: string;
  owning_module: string;
  owner: string;
  current_version: number;
  status: string;
}

export const InstitutionalControlsPage: React.FC = () => {
  const [overview, setOverview] = useState<ControlsOverview | null>(null);
  const [limits, setLimits] = useState<LimitOwnershipItem[]>([]);
  const [configs, setConfigs] = useState<ControlledConfigItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadControls = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, limRes, cfgRes] = await Promise.all([
          fetch('/api/v1/institutional-controls/overview'),
          fetch('/api/v1/risk-limits/ownership'),
          fetch('/api/v1/configuration/controlled'),
        ]);
        if (!ovRes.ok || !limRes.ok || !cfgRes.ok) {
          throw new Error('Failed to load institutional controls telemetry');
        }
        const [ovData, limData, cfgData] = await Promise.all([
          ovRes.json(),
          limRes.json(),
          cfgRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setLimits(Array.isArray(limData) ? limData : []);
          setConfigs(Array.isArray(cfgData) ? cfgData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch institutional controls');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadControls();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <Shield className="h-6 w-6 text-sky-400" aria-hidden="true" />
          Institutional Controls, Limit Ownership &amp; Config Control
        </h1>
        <p className="text-sm text-slate-400">
          Maker-checker approvals, control effectiveness &amp; deficiencies, time-limited break-glass procedures, accountable risk-limit ownership, and versioned configuration control.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading institutional controls workspace...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Active Controls / Deficiencies</span>
                <AlertTriangle className="h-4 w-4 text-amber-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.active_controls ?? 0} / {overview?.open_deficiencies ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Evidence-verified effectiveness</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Emergency Break-Glass</span>
                <Siren className="h-4 w-4 text-rose-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.active_emergency_activations ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Scoped &amp; time-limited activations</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Owned Limits / Pending Changes</span>
                <Users className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.owned_risk_limits ?? 0} / {overview?.pending_limit_changes ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">M18 accountable ownership</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Controlled Configs / Pending</span>
                <Sliders className="h-4 w-4 text-violet-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.controlled_configurations ?? 0} / {overview?.pending_config_changes ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Versioned &amp; maker-checker gated</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Risk-Limit Ownership Matrix (M18)</h2>
                <span className="text-xs text-slate-400">{limits.length} limits</span>
              </div>
              {limits.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No risk-limit ownership records yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Limit</th>
                        <th className="px-4 py-3">Risk Owner</th>
                        <th className="px-4 py-3">Escalation</th>
                        <th className="px-4 py-3">Threshold</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {limits.map((l) => (
                        <tr key={l.limit_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{l.limit_name}</td>
                          <td className="px-4 py-3 text-slate-300">{l.risk_owner}</td>
                          <td className="px-4 py-3 text-slate-400">{l.escalation_owner}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-200">
                            {l.current_threshold.toLocaleString()} {l.unit}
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
                <h2 className="text-sm font-semibold text-slate-100">Controlled Configurations (M28)</h2>
                <span className="text-xs text-slate-400">{configs.length} keys</span>
              </div>
              {configs.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No controlled configurations registered.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Config Key</th>
                        <th className="px-4 py-3">Category</th>
                        <th className="px-4 py-3">Owner</th>
                        <th className="px-4 py-3">Version</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {configs.map((c) => (
                        <tr key={c.config_key} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-mono text-xs text-slate-200">{c.config_key}</td>
                          <td className="px-4 py-3 text-slate-300">{c.category}</td>
                          <td className="px-4 py-3 text-slate-400">{c.owner}</td>
                          <td className="px-4 py-3 font-mono text-xs text-slate-300">v{c.current_version}</td>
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
