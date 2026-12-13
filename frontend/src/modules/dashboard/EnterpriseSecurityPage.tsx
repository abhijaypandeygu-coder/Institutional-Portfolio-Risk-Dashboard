import React, { useEffect, useState } from 'react';
import { Lock, ShieldAlert, KeyRound, Server, FileWarning, Scale } from 'lucide-react';

interface SecurityPosture {
  sso_providers_configured: number;
  abac_policies_active: number;
  service_identities: number;
  open_vulnerabilities: number;
  critical_vulnerabilities: number;
  active_legal_holds: number;
  privileged_access_requests: number;
}

interface SecurityVulnerability {
  vulnerability_id: string;
  severity: string;
  affected_component: string;
  status: string;
}

export const EnterpriseSecurityPage: React.FC = () => {
  const [posture, setPosture] = useState<SecurityPosture | null>(null);
  const [vulnerabilities, setVulnerabilities] = useState<SecurityVulnerability[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadSecurityData = async () => {
      setLoading(true);
      setError(null);
      try {
        const [postureRes, vulnRes] = await Promise.all([
          fetch('/api/v1/security/posture'),
          fetch('/api/v1/security/vulnerabilities'),
        ]);
        if (!postureRes.ok || !vulnRes.ok) {
          throw new Error('Failed to load enterprise security posture');
        }
        const [postureData, vulnData] = await Promise.all([
          postureRes.json(),
          vulnRes.json(),
        ]);
        if (active) {
          setPosture(postureData);
          setVulnerabilities(Array.isArray(vulnData) ? vulnData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch security posture');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadSecurityData();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
            <Lock className="h-6 w-6 text-emerald-400" />
            Enterprise Security &amp; Access Control (M26)
          </h1>
          <p className="text-sm text-slate-400">
            SSO/MFA federation, default-deny ABAC, separation of duties, service identities, vulnerability posture, and legal holds.
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading enterprise security posture...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>SSO Providers &amp; ABAC Policies</span>
                <KeyRound className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {posture?.sso_providers_configured ?? 0} / {posture?.abac_policies_active ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Configured IdPs / Active ABAC rules</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Service Identities</span>
                <Server className="h-4 w-4 text-sky-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {posture?.service_identities ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Scoped non-human credentials</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Open / Critical Vulnerabilities</span>
                <ShieldAlert className="h-4 w-4 text-amber-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {posture?.open_vulnerabilities ?? 0} /{' '}
                <span className={(posture?.critical_vulnerabilities ?? 0) > 0 ? 'text-rose-400' : 'text-emerald-400'}>
                  {posture?.critical_vulnerabilities ?? 0}
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-500">Tracked security findings</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Legal Holds / Privileged Requests</span>
                <Scale className="h-4 w-4 text-violet-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {posture?.active_legal_holds ?? 0} / {posture?.privileged_access_requests ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Active holds / Break-glass &amp; PAM</p>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
              <div className="flex items-center gap-2">
                <FileWarning className="h-4 w-4 text-amber-400" />
                <h2 className="text-sm font-semibold text-slate-100">Security Vulnerability Register</h2>
              </div>
              <span className="text-xs text-slate-400">{vulnerabilities.length} total records</span>
            </div>

            {vulnerabilities.length === 0 ? (
              <div className="p-6 text-center text-sm text-slate-500">
                No security vulnerabilities recorded.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                    <tr>
                      <th className="px-5 py-3">Vulnerability ID</th>
                      <th className="px-5 py-3">Affected Component</th>
                      <th className="px-5 py-3">Severity</th>
                      <th className="px-5 py-3">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {vulnerabilities.map((vuln) => (
                      <tr key={vuln.vulnerability_id} className="hover:bg-slate-800/30">
                        <td className="px-5 py-3 font-mono text-xs text-slate-200">{vuln.vulnerability_id}</td>
                        <td className="px-5 py-3 text-slate-300">{vuln.affected_component}</td>
                        <td className="px-5 py-3">
                          <span
                            className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                              vuln.severity.toLowerCase() === 'critical'
                                ? 'bg-rose-500/20 text-rose-300'
                                : vuln.severity.toLowerCase() === 'high'
                                ? 'bg-amber-500/20 text-amber-300'
                                : 'bg-slate-700/60 text-slate-300'
                            }`}
                          >
                            {vuln.severity}
                          </span>
                        </td>
                        <td className="px-5 py-3 text-slate-300">{vuln.status}</td>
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
