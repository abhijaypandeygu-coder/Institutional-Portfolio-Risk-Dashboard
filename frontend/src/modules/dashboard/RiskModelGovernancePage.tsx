import React, { useEffect, useState } from 'react';
import { GitBranch, AlertTriangle, CalendarClock, ShieldOff, Layers } from 'lucide-react';

interface RiskModelGovOverview {
  total_registered_models: number;
  open_model_risk_issues: number;
  overdue_periodic_reviews: number;
  configured_fallback_policies: number;
  active_fallback_events: number;
}

interface ModelIssueItem {
  issue_id: string;
  model_id: string;
  model_version: string;
  severity: string;
  risk_restriction_applied: string;
  assigned_owner: string;
  status: string;
}

interface FallbackEventItem {
  event_id: string;
  model_id: string;
  policy_id: string;
  result_state: string;
  is_prior_lkg: boolean;
  lkg_age_minutes: number | null;
}

export const RiskModelGovernancePage: React.FC = () => {
  const [overview, setOverview] = useState<RiskModelGovOverview | null>(null);
  const [issues, setIssues] = useState<ModelIssueItem[]>([]);
  const [fallbacks, setFallbacks] = useState<FallbackEventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadData = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, issRes, fbRes] = await Promise.all([
          fetch('/api/v1/risk-models/governance/overview'),
          fetch('/api/v1/risk-models/issues'),
          fetch('/api/v1/risk-models/fallback/events'),
        ]);
        if (!ovRes.ok || !issRes.ok || !fbRes.ok) {
          throw new Error('Failed to load risk-model governance telemetry');
        }
        const [ovData, issData, fbData] = await Promise.all([
          ovRes.json(),
          issRes.json(),
          fbRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setIssues(Array.isArray(issData) ? issData : []);
          setFallbacks(Array.isArray(fbData) ? fbData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch risk-model governance');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadData();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <GitBranch className="h-6 w-6 text-violet-400" aria-hidden="true" />
          Risk-Model Governance, Escalation &amp; Fallback (M21)
        </h1>
        <p className="text-sm text-slate-400">
          Model inventory lifecycle, independent validation, parameter &amp; factor reviews, model-risk issue escalation, periodic reapproval, and controlled fallback behavior.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading risk-model governance workspace...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Registered Risk Models</span>
                <Layers className="h-4 w-4 text-sky-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.total_registered_models ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">M21 governed inventory</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Open Model-Risk Issues</span>
                <AlertTriangle className="h-4 w-4 text-amber-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.open_model_risk_issues ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Escalation &amp; remediation</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Overdue Periodic Reviews</span>
                <CalendarClock className="h-4 w-4 text-rose-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.overdue_periodic_reviews ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Reapproval compliance</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Fallback Policies / Active</span>
                <ShieldOff className="h-4 w-4 text-violet-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.configured_fallback_policies ?? 0} / {overview?.active_fallback_events ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Governed degraded states</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Model-Risk Issues &amp; Restrictions</h2>
                <span className="text-xs text-slate-400">{issues.length} issues</span>
              </div>
              {issues.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No model-risk issues recorded.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Model</th>
                        <th className="px-4 py-3">Severity</th>
                        <th className="px-4 py-3">Restriction</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {issues.map((iss) => (
                        <tr key={iss.issue_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">
                            {iss.model_id} (v{iss.model_version})
                          </td>
                          <td className="px-4 py-3 text-amber-300">{iss.severity}</td>
                          <td className="px-4 py-3 text-rose-300">{iss.risk_restriction_applied}</td>
                          <td className="px-4 py-3 text-slate-300">{iss.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Fallback Events &amp; LKG Staleness</h2>
                <span className="text-xs text-slate-400">{fallbacks.length} events</span>
              </div>
              {fallbacks.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No fallback activations recorded.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Event ID</th>
                        <th className="px-4 py-3">Model</th>
                        <th className="px-4 py-3">State</th>
                        <th className="px-4 py-3">Prior LKG</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {fallbacks.map((fb) => (
                        <tr key={fb.event_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-mono text-xs text-slate-200">{fb.event_id}</td>
                          <td className="px-4 py-3 text-slate-300">{fb.model_id}</td>
                          <td className="px-4 py-3 text-amber-300">{fb.result_state}</td>
                          <td className="px-4 py-3 text-slate-400">
                            {fb.is_prior_lkg ? `Yes (${fb.lkg_age_minutes ?? '?'}m)` : 'No'}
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
