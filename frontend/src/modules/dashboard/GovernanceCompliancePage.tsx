import React, { useEffect, useState } from 'react';
import { Landmark, FileCheck2, GitBranch, ClipboardCheck, ShieldAlert } from 'lucide-react';

export const GovernanceCompliancePage: React.FC = () => {
  const [datasets, setDatasets] = useState<any[]>([]);
  const [models, setModels] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [changes, setChanges] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [dRes, mRes, aRes, cRes, rRes] = await Promise.all([
          fetch('/api/v1/governance/datasets'),
          fetch('/api/v1/models'),
          fetch('/api/v1/governance/approvals'),
          fetch('/api/v1/governance/changes'),
          fetch('/api/v1/regulatory/reports'),
        ]);
        if (!dRes.ok || !mRes.ok || !aRes.ok || !cRes.ok || !rRes.ok) {
          throw new Error('Failed to load M21-M23 governance & regulatory data');
        }
        if (active) {
          setDatasets(await dRes.json());
          setModels(await mRes.json());
          setApprovals(await aRes.json());
          setChanges(await cRes.json());
          setReports(await rRes.json());
        }
      } catch (err: any) {
        if (active) setError(err?.message || 'Unable to load governance dashboard');
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, []);

  const pendingApprovals = approvals.filter((a) => a.status === 'PENDING').length;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <Landmark className="w-5 h-5 text-cyan-400" />
          M21–M23 Governance, Audit, Lineage & Regulatory Reporting
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Data Lineage & Certification, Model Inventory Lifecycle, Separation-of-Duties Approvals, Change Management & Regulatory Filings
        </p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-3">
          <div className="text-xs text-slate-400">Governed Datasets</div>
          <div className="text-2xl font-semibold text-white mt-1">{datasets.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-3">
          <div className="text-xs text-slate-400">Governed Models</div>
          <div className="text-2xl font-semibold text-white mt-1">{models.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-amber-500/20 rounded-xl p-3">
          <div className="text-xs text-amber-400">Pending Approvals</div>
          <div className="text-2xl font-semibold text-amber-300 mt-1">{pendingApprovals}</div>
        </div>
        <div className="bg-slate-900/70 border border-cyan-500/20 rounded-xl p-3">
          <div className="text-xs text-cyan-400">Change Requests</div>
          <div className="text-2xl font-semibold text-cyan-300 mt-1">{changes.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-emerald-500/20 rounded-xl p-3">
          <div className="text-xs text-emerald-400">Regulatory Reports</div>
          <div className="text-2xl font-semibold text-emerald-300 mt-1">{reports.length}</div>
        </div>
      </div>

      {error && (
        <div className="bg-rose-500/10 border border-rose-500/30 text-rose-300 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-400 py-8 text-center">Loading governance workspace...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <GitBranch className="w-4 h-4 text-cyan-400" />
              M22 Governed Datasets & Ownership
            </h3>
            {datasets.length === 0 ? (
              <p className="text-xs text-slate-400">No governed datasets registered yet.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {datasets.map((d) => (
                  <div key={d.dataset_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 flex justify-between">
                    <div>
                      <div className="font-medium text-white">{d.dataset_code} — {d.dataset_name}</div>
                      <div className="text-slate-400 mt-0.5">
                        Domain: {d.data_domain} · Owner: {d.business_owner} · Steward: {d.data_steward}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300 h-fit">v{d.current_version}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <ClipboardCheck className="w-4 h-4 text-amber-400" />
              M22 Approval Center (Separation of Duties)
            </h3>
            {approvals.length === 0 ? (
              <p className="text-xs text-slate-400">No approval requests recorded.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {approvals.map((a) => (
                  <div key={a.approval_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 flex justify-between">
                    <div>
                      <div className="font-medium text-white">{a.workflow_type} · {a.target_entity_id}</div>
                      <div className="text-slate-400 mt-0.5">Requester: {a.requester_id}</div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 h-fit">{a.status}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <FileCheck2 className="w-4 h-4 text-emerald-400" />
              M21 Model Inventory Registry
            </h3>
            {models.length === 0 ? (
              <p className="text-xs text-slate-400">No governed models registered yet.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {models.map((m) => (
                  <div key={m.model_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 flex justify-between">
                    <div>
                      <div className="font-medium text-white">{m.model_code} — {m.model_name}</div>
                      <div className="text-slate-400 mt-0.5">
                        {m.model_category} · Dev: {m.model_developer} · Owner: {m.model_owner}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 h-fit">v{m.current_version}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-purple-400" />
              M23 Regulatory Reports & Submissions
            </h3>
            {reports.length === 0 ? (
              <p className="text-xs text-slate-400">No regulatory reports generated yet.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {reports.map((r) => (
                  <div key={r.report_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 flex justify-between">
                    <div>
                      <div className="font-medium text-white">{r.report_id} · {r.portfolio_id} ({r.reporting_period})</div>
                      <div className="text-slate-400 mt-0.5">
                        Template v{r.template_schema_version} · Prepared by: {r.prepared_by}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-purple-500/15 text-purple-300 h-fit">{r.status}</span>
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
