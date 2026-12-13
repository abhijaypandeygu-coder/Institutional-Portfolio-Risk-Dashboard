import React, { useEffect, useState } from 'react';
import { BookOpenCheck, FileText, GitCommitHorizontal, CheckCircle2, ShieldAlert } from 'lucide-react';

interface MethodologyOverview {
  total_methodologies: number;
  approved_methodologies: number;
  versions_under_review: number;
  independent_reviews_recorded: number;
  changelog_entries: number;
}

interface MethodologyItem {
  methodology_id: string;
  metric_id: string;
  metric_name: string;
  category: string;
  owning_module: string;
  owner: string;
  use_classification: string;
  current_approved_version: string | null;
  lifecycle_status: string;
  downstream_dependencies: string[];
}

export const MethodologyGovernancePage: React.FC = () => {
  const [overview, setOverview] = useState<MethodologyOverview | null>(null);
  const [items, setItems] = useState<MethodologyItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadMethodologies = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, listRes] = await Promise.all([
          fetch('/api/v1/methodologies/overview'),
          fetch('/api/v1/methodologies'),
        ]);
        if (!ovRes.ok || !listRes.ok) {
          throw new Error('Failed to load formal methodology registry');
        }
        const [ovData, listData] = await Promise.all([ovRes.json(), listRes.json()]);
        if (active) {
          setOverview(ovData);
          setItems(Array.isArray(listData) ? listData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load methodology governance');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadMethodologies();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <BookOpenCheck className="h-6 w-6 text-emerald-400" aria-hidden="true" />
          Formal Methodology Governance (M21)
        </h1>
        <p className="text-sm text-slate-400">
          Versioned mathematical specifications, explicit assumptions and limitations, independent implementation reviews, separation-of-duties approvals, and changelogs.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading formal methodology registry...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Registered / Approved</span>
                <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.total_methodologies ?? 0} / {overview?.approved_methodologies ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Governed specifications</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Under Independent Review</span>
                <ShieldAlert className="h-4 w-4 text-amber-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.versions_under_review ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Pending validator sign-off</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Independent Reviews</span>
                <FileText className="h-4 w-4 text-sky-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.independent_reviews_recorded ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Mathematical &amp; code checks</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Changelog Entries</span>
                <GitCommitHorizontal className="h-4 w-4 text-violet-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.changelog_entries ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Immutable version history</p>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
              <h2 className="text-sm font-semibold text-slate-100">Methodology Registry</h2>
              <span className="text-xs text-slate-400">{items.length} methodologies</span>
            </div>
            {items.length === 0 ? (
              <div className="p-6 text-center text-sm text-slate-500">
                No formal methodologies registered in database yet.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                    <tr>
                      <th className="px-4 py-3">Methodology ID</th>
                      <th className="px-4 py-3">Metric</th>
                      <th className="px-4 py-3">Module</th>
                      <th className="px-4 py-3">Approved Ver</th>
                      <th className="px-4 py-3">Use Classification</th>
                      <th className="px-4 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {items.map((item) => (
                      <tr key={item.methodology_id} className="hover:bg-slate-800/30">
                        <td className="px-4 py-3 font-mono text-xs text-slate-200">{item.methodology_id}</td>
                        <td className="px-4 py-3 text-slate-200 font-medium">{item.metric_name}</td>
                        <td className="px-4 py-3 text-slate-300">{item.owning_module}</td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-400">
                          {item.current_approved_version ?? '—'}
                        </td>
                        <td className="px-4 py-3 text-slate-300">{item.use_classification}</td>
                        <td className="px-4 py-3 text-slate-300">{item.lifecycle_status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
