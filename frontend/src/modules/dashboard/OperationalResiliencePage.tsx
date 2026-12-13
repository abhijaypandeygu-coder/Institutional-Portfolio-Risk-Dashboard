import React, { useEffect, useState } from 'react';
import { Activity, HardDriveDownload, ShieldAlert, Wrench, Gauge, Server } from 'lucide-react';

interface OperationsOverview {
  overall_status: string;
  total_services: number;
  degraded_services: number;
  unavailable_services: number;
  verified_backups: number;
  failed_backups: number;
  passed_restore_tests: number;
  dr_plans_count: number;
  active_alerts: number;
  open_incidents: number;
  active_maintenance_windows: number;
  timestamp: string;
}

interface OperationalServiceItem {
  service_id: string;
  service_name: string;
  module_ownership: string;
  criticality: string;
  deployment_stage: string;
  rto_minutes: number;
  rpo_minutes: number;
  status: string;
}

interface CapacityForecastItem {
  forecast_id: string;
  dimension: string;
  current_utilization_pct: number;
  monthly_growth_rate_pct: number;
  projected_days_to_threshold: number | null;
  assumptions: string;
}

export const OperationalResiliencePage: React.FC = () => {
  const [overview, setOverview] = useState<OperationsOverview | null>(null);
  const [services, setServices] = useState<OperationalServiceItem[]>([]);
  const [forecasts, setForecasts] = useState<CapacityForecastItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadOperations = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, svcRes, capRes] = await Promise.all([
          fetch('/api/v1/operations/overview'),
          fetch('/api/v1/operations/services'),
          fetch('/api/v1/operations/capacity/forecasts'),
        ]);
        if (!ovRes.ok || !svcRes.ok || !capRes.ok) {
          throw new Error('Failed to load operational resilience telemetry');
        }
        const [ovData, svcData, capData] = await Promise.all([
          ovRes.json(),
          svcRes.json(),
          capRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setServices(Array.isArray(svcData) ? svcData : []);
          setForecasts(Array.isArray(capData) ? capData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch resilience data');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadOperations();
    return () => {
      active = false;
    };
  }, []);

  const statusTone =
    overview?.overall_status === 'HEALTHY'
      ? 'text-emerald-400'
      : overview?.overall_status === 'DEGRADED'
      ? 'text-amber-400'
      : 'text-rose-400';

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
            <Activity className="h-6 w-6 text-sky-400" />
            Operational Resilience &amp; Observability (M30 / M28)
          </h1>
          <p className="text-sm text-slate-400">
            Dependency-aware service health, governed backups &amp; isolated restore verification, DR plans, alerts, maintenance, and capacity forecasts.
          </p>
        </div>
        {overview && (
          <div className="rounded-lg border border-slate-800 bg-slate-900/70 px-3 py-1.5 text-xs text-slate-300">
            Platform Status: <span className={`font-semibold ${statusTone}`}>{overview.overall_status}</span>
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading operational resilience workspace...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Registered Services (Degraded / Down)</span>
                <Server className="h-4 w-4 text-sky-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.total_services ?? 0}{' '}
                <span className="text-sm font-normal text-slate-400">
                  ({overview?.degraded_services ?? 0} / {overview?.unavailable_services ?? 0})
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-500">Dependency-aware registry</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Verified Backups / Restore Tests</span>
                <HardDriveDownload className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.verified_backups ?? 0} / {overview?.passed_restore_tests ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Failed backups: {overview?.failed_backups ?? 0} · DR Plans: {overview?.dr_plans_count ?? 0}
              </p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Active Alerts / Open Incidents</span>
                <ShieldAlert className="h-4 w-4 text-amber-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.active_alerts ?? 0} / {overview?.open_incidents ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Deduplicated alerts &amp; incidents</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Active Maintenance Windows</span>
                <Wrench className="h-4 w-4 text-violet-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.active_maintenance_windows ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Scoped operational controls</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Service Health &amp; RTO/RPO Matrix</h2>
                <span className="text-xs text-slate-400">{services.length} services</span>
              </div>
              {services.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No services registered yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Service</th>
                        <th className="px-4 py-3">Criticality</th>
                        <th className="px-4 py-3">RTO / RPO</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {services.map((svc) => (
                        <tr key={svc.service_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 text-slate-200 font-medium">{svc.service_name}</td>
                          <td className="px-4 py-3 text-slate-300">{svc.criticality}</td>
                          <td className="px-4 py-3 text-slate-400">
                            {svc.rto_minutes}m / {svc.rpo_minutes}m
                          </td>
                          <td className="px-4 py-3 text-slate-300">{svc.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <div className="flex items-center gap-2">
                  <Gauge className="h-4 w-4 text-sky-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Capacity Forecasts &amp; Assumptions</h2>
                </div>
                <span className="text-xs text-slate-400">{forecasts.length} dimensions</span>
              </div>
              {forecasts.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No capacity forecasts recorded.</div>
              ) : (
                <div className="divide-y divide-slate-800/70">
                  {forecasts.map((fc) => (
                    <div key={fc.forecast_id} className="p-4 space-y-1">
                      <div className="flex items-center justify-between text-sm">
                        <span className="font-medium text-slate-200">{fc.dimension}</span>
                        <span className="text-slate-300">
                          {fc.current_utilization_pct.toFixed(1)}% (+{fc.monthly_growth_rate_pct.toFixed(1)}%/mo)
                        </span>
                      </div>
                      <div className="text-xs text-slate-400">
                        Projected days to 85% threshold: {fc.projected_days_to_threshold ?? 'N/A'} · {fc.assumptions}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
