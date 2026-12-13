import React, { useEffect, useState } from 'react';
import { Rocket, RotateCcw, BookOpen, GitBranch, AlertTriangle } from 'lucide-react';

interface ProdOpsOverview {
  total_deployments: number;
  failed_deployments: number;
  environment_promotions: number;
  rollbacks_executed: number;
  runbooks_registered: number;
}

interface DeploymentItem {
  deployment_id: string;
  application_version: string;
  source_revision: string;
  environment: string;
  schema_revision: string;
  health_check_passed: boolean;
  smoke_tests_passed: boolean;
  status: string;
}

interface RunbookItem {
  runbook_id: string;
  category: string;
  title: string;
  owner: string;
  tested: boolean;
}

export const ProductionOpsPage: React.FC = () => {
  const [overview, setOverview] = useState<ProdOpsOverview | null>(null);
  const [deployments, setDeployments] = useState<DeploymentItem[]>([]);
  const [runbooks, setRunbooks] = useState<RunbookItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadProdOps = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, depRes, rbRes] = await Promise.all([
          fetch('/api/v1/operations/prod-ops/overview'),
          fetch('/api/v1/operations/deployments'),
          fetch('/api/v1/operations/runbooks'),
        ]);
        if (!ovRes.ok || !depRes.ok || !rbRes.ok) {
          throw new Error('Failed to load production operations telemetry');
        }
        const [ovData, depData, rbData] = await Promise.all([
          ovRes.json(),
          depRes.json(),
          rbRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setDeployments(Array.isArray(depData) ? depData : []);
          setRunbooks(Array.isArray(rbData) ? rbData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch production operations');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadProdOps();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <Rocket className="h-6 w-6 text-emerald-400" aria-hidden="true" />
          Production Operations, CI/CD &amp; Runbooks (M28)
        </h1>
        <p className="text-sm text-slate-400">
          Verified deployments, Dev → Test → Staging → Production promotion gates, non-destructive rollbacks, redacted structured logs, and executable runbooks.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading production operations workspace...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Deployments / Failed</span>
                <Rocket className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.total_deployments ?? 0} / {overview?.failed_deployments ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Health &amp; smoke verified</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Environment Promotions</span>
                <GitBranch className="h-4 w-4 text-sky-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.environment_promotions ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Gated release pipeline</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Rollbacks Executed</span>
                <RotateCcw className="h-4 w-4 text-amber-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.rollbacks_executed ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">DB-safe release recovery</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Operational Runbooks</span>
                <BookOpen className="h-4 w-4 text-violet-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.runbooks_registered ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Executable SRE procedures</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Deployment History</h2>
                <span className="text-xs text-slate-400">{deployments.length} records</span>
              </div>
              {deployments.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No deployments recorded yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Version</th>
                        <th className="px-4 py-3">Env</th>
                        <th className="px-4 py-3">Schema</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {deployments.map((d) => (
                        <tr key={d.deployment_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{d.application_version}</td>
                          <td className="px-4 py-3 text-slate-300">{d.environment}</td>
                          <td className="px-4 py-3 font-mono text-xs text-slate-400">{d.schema_revision}</td>
                          <td className="px-4 py-3 text-slate-300">{d.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Executable Runbook Library</h2>
                <span className="text-xs text-slate-400">{runbooks.length} runbooks</span>
              </div>
              {runbooks.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No runbooks registered in DB yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Category</th>
                        <th className="px-4 py-3">Title</th>
                        <th className="px-4 py-3">Owner</th>
                        <th className="px-4 py-3">Tested</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {runbooks.map((rb) => (
                        <tr key={rb.runbook_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-mono text-xs text-sky-300">{rb.category}</td>
                          <td className="px-4 py-3 text-slate-200">{rb.title}</td>
                          <td className="px-4 py-3 text-slate-400">{rb.owner}</td>
                          <td className="px-4 py-3 text-slate-300">{rb.tested ? 'Yes' : 'No'}</td>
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
