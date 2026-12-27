import { UpstoxBrokerPanel } from '../../../components/UpstoxBrokerPanel';
import React, { useState, useEffect, useCallback } from 'react';
import { X } from 'lucide-react';
import {
  ActiveBreachSummaryResponse,
  ActiveBreachItem,
  RecentAlertSummaryResponse,
  AlertFeedItem,
  AlertDetailResponse,
  AlertTimelineEvent,
  AlertsPreferenceResponse,
  AlertsSavedViewResponse,
} from '../../../types/dashboard';
import { ActiveBreachSummary } from './components/ActiveBreachSummary';
import { ActiveBreachTable } from './components/ActiveBreachTable';
import { RecentAlertSummary } from './components/RecentAlertSummary';
import { RecentAlertFeed } from './components/RecentAlertFeed';
import { AlertDetailDrawer } from './components/AlertDetailDrawer';

interface AlertsDashboardPageProps {
  portfolioId?: string;
}

export const AlertsDashboardPage: React.FC<AlertsDashboardPageProps> = ({ portfolioId }) => {
  // Filters & Controls
  const [selectedPortfolioId, setSelectedPortfolioId] = useState<string>(portfolioId || '');
  const [availablePortfolios, setAvailablePortfolios] = useState<Array<{ portfolio_id: string; portfolio_name: string }>>([]);
  const [severityFilter, setSeverityFilter] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [activeTab, setActiveTab] = useState<'all' | 'breaches' | 'alerts'>('all');
  const [autoRefresh, setAutoRefresh] = useState<boolean>(true);
  const [refreshInterval, setRefreshInterval] = useState<number>(10); // seconds

  useEffect(() => {
    if (portfolioId) {
      setSelectedPortfolioId(portfolioId);
    }
  }, [portfolioId]);

  // Fetch available portfolios dynamically
  useEffect(() => {
    const fetchPortfolios = async () => {
      try {
        const res = await fetch('/api/v1/portfolios?limit=50');
        if (res.ok) {
          const list = await res.json();
          if (Array.isArray(list)) {
            setAvailablePortfolios(list);
          }
        }
      } catch (err) {
        console.error('Failed to load portfolios for alerts dashboard:', err);
      }
    };
    fetchPortfolios();
  }, []);

  // Data States
  const [breachSummary, setBreachSummary] = useState<ActiveBreachSummaryResponse | null>(null);
  const [breaches, setBreaches] = useState<ActiveBreachItem[]>([]);
  const [alertSummary, setAlertSummary] = useState<RecentAlertSummaryResponse | null>(null);
  const [alertFeed, setAlertFeed] = useState<AlertFeedItem[]>([]);
  const [selectedAlertDetail, setSelectedAlertDetail] = useState<AlertDetailResponse | null>(null);
  const [alertHistory, setAlertHistory] = useState<AlertTimelineEvent[]>([]);
  const [preferences, setPreferences] = useState<AlertsPreferenceResponse | null>(null);
  const [savedViews, setSavedViews] = useState<AlertsSavedViewResponse[]>([]);

  // Loading & Feedback
  const [loading, setLoading] = useState<boolean>(false);
  const [historyLoading, setHistoryLoading] = useState<boolean>(false);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [bannerMessage, setBannerMessage] = useState<{ text: string; type: 'info' | 'warn' | 'success' | 'error' } | null>(null);

  const selectedAlertId = selectedAlertDetail?.alert?.alert_id ?? selectedAlertDetail?.alert_id;
  const activeBreachCount = breachSummary?.counts?.total_active ?? breachSummary?.total_active_breaches ?? 0;
  const unacknowledgedAlertCount = alertSummary?.counts?.unacknowledged ?? alertSummary?.unacknowledged_alerts ?? 0;

  const extractErrorMessage = async (res: Response, fallback: string): Promise<string> => {
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') return body.detail;
      if (Array.isArray(body?.detail)) {
        return body.detail.map((d: any) => d?.msg || String(d)).join('; ');
      }
      if (body?.error?.message) return body.error.message;
      if (body?.message) return body.message;
    } catch {
      // ignore JSON parse failure
    }
    return `${fallback} (HTTP ${res.status})`;
  };

  // Fetch Summaries & Feeds
  const fetchData = useCallback(async () => {
    const errors: string[] = [];
    try {
      // 1. Breach Summary & List
      const breachSumParams = new URLSearchParams();
      if (selectedPortfolioId) breachSumParams.append('portfolio_id', selectedPortfolioId);
      const bSumRes = await fetch(`/api/v1/dashboard/alerts/breaches/summary?${breachSumParams.toString()}`);
      if (bSumRes.ok) {
        setBreachSummary(await bSumRes.json());
      } else {
        errors.push(`Breach summary failed (HTTP ${bSumRes.status})`);
      }

      const breachListParams = new URLSearchParams();
      if (selectedPortfolioId) breachListParams.append('portfolio_id', selectedPortfolioId);
      if (severityFilter) breachListParams.append('severity', severityFilter);
      const bListRes = await fetch(`/api/v1/dashboard/alerts/breaches?${breachListParams.toString()}`);
      if (bListRes.ok) {
        const bData = await bListRes.json();
        setBreaches(Array.isArray(bData) ? bData : (bData.items || []));
      } else {
        errors.push(`Active breaches list failed (HTTP ${bListRes.status})`);
      }

      // 2. Alert Summary & Feed
      const alertSumParams = new URLSearchParams();
      if (selectedPortfolioId) alertSumParams.append('portfolio_id', selectedPortfolioId);
      const aSumRes = await fetch(`/api/v1/dashboard/alerts/summary?${alertSumParams.toString()}`);
      if (aSumRes.ok) {
        setAlertSummary(await aSumRes.json());
      } else {
        errors.push(`Alert summary failed (HTTP ${aSumRes.status})`);
      }

      const alertFeedParams = new URLSearchParams();
      if (selectedPortfolioId) alertFeedParams.append('portfolio_id', selectedPortfolioId);
      if (severityFilter) alertFeedParams.append('severity', severityFilter);
      if (statusFilter) alertFeedParams.append('status', statusFilter);
      const aFeedRes = await fetch(`/api/v1/dashboard/alerts/feed?${alertFeedParams.toString()}`);
      if (aFeedRes.ok) {
        const aData = await aFeedRes.json();
        setAlertFeed(Array.isArray(aData) ? aData : (aData.items || []));
      } else {
        errors.push(`Alert feed failed (HTTP ${aFeedRes.status})`);
      }

      setFetchError(errors.length > 0 ? errors.join(' · ') : null);
    } catch (err) {
      console.error('Error fetching alerts dashboard data:', err);
      setFetchError('Unable to load alerts and breaches from the server. Displayed data may be incomplete.');
    }
  }, [selectedPortfolioId, severityFilter, statusFilter]);

  // Initial & Auto Refresh
  useEffect(() => {
    setLoading(true);
    fetchData().finally(() => setLoading(false));
  }, [fetchData]);

  useEffect(() => {
    if (!autoRefresh) return;
    const timer = setInterval(() => {
      fetchData();
    }, refreshInterval * 1000);
    return () => clearInterval(timer);
  }, [autoRefresh, refreshInterval, fetchData]);

  // Load Preferences & Views
  useEffect(() => {
    const fetchPrefs = async () => {
      try {
        const pRes = await fetch('/api/v1/dashboard/alerts/preferences/me');
        if (pRes.ok) {
          const p = await pRes.json();
          setPreferences(p);
          const intervalSec = p.auto_refresh_interval_seconds ?? p.auto_refresh_interval_sec;
          if (intervalSec) setRefreshInterval(intervalSec);
        }
        const vRes = await fetch('/api/v1/dashboard/alerts/saved-views');
        if (vRes.ok) {
          setSavedViews(await vRes.json());
        }
      } catch (err) {
        console.error('Error loading preferences:', err);
      }
    };
    fetchPrefs();
  }, []);

  // Fetch Alert Detail & History
  const handleSelectAlert = async (item: AlertFeedItem) => {
    try {
      const dRes = await fetch(`/api/v1/dashboard/alerts/${item.alert_id}`);
      if (dRes.ok) {
        setSelectedAlertDetail(await dRes.json());
      }
      setHistoryLoading(true);
      const hRes = await fetch(`/api/v1/dashboard/alerts/${item.alert_id}/history`);
      if (hRes.ok) {
        const h = await hRes.json();
        setAlertHistory(h.events || []);
      }
    } catch (err) {
      console.error('Error fetching alert details:', err);
    } finally {
      setHistoryLoading(false);
    }
  };

  // Actions
  const handleAcknowledgeAlert = async (alertId: string, notes?: string) => {
    try {
      const res = await fetch(`/api/v1/dashboard/alerts/${alertId}/acknowledge`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ notes }),
      });
      if (res.ok) {
        const data = await res.json();
        setBannerMessage({ text: data.message || 'Alert acknowledged.', type: 'success' });
        fetchData();
        if (selectedAlertId === alertId) {
          handleSelectAlert({ alert_id: alertId } as AlertFeedItem);
        }
      } else {
        setBannerMessage({ text: await extractErrorMessage(res, 'Failed to acknowledge alert'), type: 'error' });
      }
    } catch {
      setBannerMessage({ text: 'Network error while acknowledging alert.', type: 'error' });
    }
  };

  const handleAssignAlert = async (alertId: string, assignedTo: string, notes?: string) => {
    try {
      const res = await fetch(`/api/v1/dashboard/alerts/${alertId}/assign`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ assigned_to: assignedTo, notes }),
      });
      if (res.ok) {
        const data = await res.json();
        setBannerMessage({ text: data.message || 'Alert assigned.', type: 'success' });
        fetchData();
        if (selectedAlertId === alertId) {
          handleSelectAlert({ alert_id: alertId } as AlertFeedItem);
        }
      } else {
        setBannerMessage({ text: await extractErrorMessage(res, 'Failed to assign alert'), type: 'error' });
      }
    } catch {
      setBannerMessage({ text: 'Network error while assigning alert.', type: 'error' });
    }
  };

  const handleCloseAlert = async (alertId: string, rationale: string, notes?: string) => {
    try {
      const res = await fetch(`/api/v1/dashboard/alerts/${alertId}/close`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ resolution_rationale: rationale, notes }),
      });
      if (res.ok) {
        const data = await res.json();
        setBannerMessage({
          text: data.warning_note ? `${data.message} (${data.warning_note})` : (data.message || 'Alert closed.'),
          type: data.warning_note ? 'warn' : 'success',
        });
        fetchData();
        if (selectedAlertId === alertId) {
          handleSelectAlert({ alert_id: alertId } as AlertFeedItem);
        }
      } else {
        setBannerMessage({ text: await extractErrorMessage(res, 'Failed to close alert'), type: 'error' });
      }
    } catch {
      setBannerMessage({ text: 'Network error while closing alert.', type: 'error' });
    }
  };

  const handleReopenAlert = async (alertId: string, notes?: string) => {
    try {
      const res = await fetch(`/api/v1/dashboard/alerts/${alertId}/reopen`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ notes }),
      });
      if (res.ok) {
        const data = await res.json();
        setBannerMessage({ text: data.message || 'Alert reopened.', type: 'info' });
        fetchData();
        if (selectedAlertId === alertId) {
          handleSelectAlert({ alert_id: alertId } as AlertFeedItem);
        }
      } else {
        setBannerMessage({ text: await extractErrorMessage(res, 'Failed to reopen alert'), type: 'error' });
      }
    } catch {
      setBannerMessage({ text: 'Network error while reopening alert.', type: 'error' });
    }
  };

  const handleAcknowledgeBreach = async (breachId: string) => {
    try {
      const res = await fetch(`/api/v1/dashboard/alerts/breaches/${breachId}/acknowledge`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ notes: 'Acknowledged via Institutional Alerts Dashboard' }),
      });
      if (res.ok) {
        const data = await res.json();
        setBannerMessage({ text: data.message || 'Breach acknowledged.', type: 'success' });
        fetchData();
      } else {
        setBannerMessage({ text: await extractErrorMessage(res, 'Failed to acknowledge breach'), type: 'error' });
      }
    } catch {
      setBannerMessage({ text: 'Network error while acknowledging breach.', type: 'error' });
    }
  };

  return (
    <div className="min-w-0 text-ink space-y-7">
      {/* Top Banner / Breadcrumb */}
      <div className="workspace-hero flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold text-ink ">Risk Alerts</h1>
          <p className="text-xs text-muted mt-1">
            Review active limit breaches, investigate alerts, and track resolution.
          </p>
        </div>

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Portfolio filter */}
          <select
            aria-label="Filter alerts by portfolio" value={selectedPortfolioId}
            onChange={(e) => setSelectedPortfolioId(e.target.value)}
            className="max-w-full px-3 py-1.5 bg-surface border border-line-strong rounded text-xs text-secondary font-sans focus:outline-none focus:border-indigo-500"
          >
            <option value="">All Portfolios</option>
            {availablePortfolios.map((p) => (
              <option key={p.portfolio_id} value={p.portfolio_id}>
                {p.portfolio_name ? `${p.portfolio_id} (${p.portfolio_name})` : p.portfolio_id}
              </option>
            ))}
          </select>

          {/* Severity filter */}
          <select
            aria-label="Filter alerts by severity"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="max-w-full px-3 py-1.5 bg-surface border border-line-strong rounded text-xs text-secondary font-sans focus:outline-none focus:border-indigo-500"
          >
            <option value="">All Severities</option>
            <option value="EMERGENCY">Emergency (L3)</option>
            <option value="CRITICAL">Critical (L2)</option>
            <option value="WARNING">Warning (L1)</option>
            <option value="LOW">Low</option>
            <option value="INFO">Info</option>
          </select>

          {/* Status filter */}
          <select
            aria-label="Filter alerts by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="max-w-full px-3 py-1.5 bg-surface border border-line-strong rounded text-xs text-secondary font-sans focus:outline-none focus:border-indigo-500"
          >
            <option value="">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="TRIGGERED">Triggered</option>
            <option value="ACKNOWLEDGED">Acknowledged</option>
            <option value="INVESTIGATING">Investigating</option>
            <option value="ESCALATED">Escalated</option>
            <option value="REOPENED">Reopened</option>
            <option value="RESOLVED">Resolved</option>
            <option value="CLOSED">Closed</option>
          </select>

          {/* Auto Refresh Toggle */}
          <button
            type="button"
            onClick={() => setAutoRefresh(!autoRefresh)}
            className={`px-3 py-1.5 rounded text-xs font-sans border transition ${
              autoRefresh
                ? 'bg-positive-soft/60 border-positive/20 text-positive'
                : 'bg-surface border-line-strong text-muted'
            }`}
          >
            Auto {autoRefresh ? `ON (${refreshInterval}s)` : 'OFF'}
          </button>

          <button
            type="button"
            onClick={() => fetchData()}
            className="px-3 py-1.5 bg-brand hover:bg-brand-hover text-white rounded text-xs font-semibold transition"
          >
            Refresh
          </button>
        </div>
      </div>

      {/* Fetch Error Banner */}
      {fetchError && (
        <div
          role="alert"
          className="p-3 rounded text-xs flex items-center justify-between border bg-negative-soft/70 border-negative/20 text-negative"
        >
          <span>{fetchError}</span>
          <button
            type="button"
            onClick={() => fetchData()}
            className="ml-4 px-2 py-0.5 rounded border border-negative/30 hover:bg-negative-soft text-negative font-semibold"
          >
            Retry
          </button>
        </div>
      )}

      {/* Banner Notice */}
      {bannerMessage && (
        <div
          role={bannerMessage.type === 'error' ? 'alert' : 'status'}
          className={`p-3 rounded text-xs flex items-center justify-between border ${
            bannerMessage.type === 'error'
              ? 'bg-negative-soft/70 border-negative/20 text-negative'
              : bannerMessage.type === 'warn'
              ? 'bg-warning-soft/70 border-warning/20 text-warning'
              : bannerMessage.type === 'info'
              ? 'bg-brand-soft/70 border-brand/20 text-brand'
              : 'bg-positive-soft/70 border-positive/20 text-positive'
          }`}
        >
          <span>{bannerMessage.text}</span>
          <button
            type="button"
            onClick={() => setBannerMessage(null)}
            className="ml-4 p-0.5 rounded hover:bg-subtle/50 text-muted hover:text-secondary"
            aria-label="Dismiss message"
          >
            <X className="size-3.5" />
          </button>
        </div>
      )}

      {/* Tab Navigation */}
      <div className="flex border-b border-line space-x-4 text-xs">
        <button
          type="button"
          onClick={() => setActiveTab('all')}
          className={`pb-2.5 font-medium transition ${
            activeTab === 'all'
              ? 'border-b-2 border-indigo-500 text-brand font-bold'
              : 'text-muted hover:text-secondary'
          }`}
        >
          All Activity & Metrics
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('breaches')}
          className={`pb-2.5 font-medium transition flex items-center gap-1.5 ${
            activeTab === 'breaches'
              ? 'border-b-2 border-indigo-500 text-brand font-bold'
              : 'text-muted hover:text-secondary'
          }`}
        >
          <span>Active Limit Breaches</span>
          {activeBreachCount > 0 && (
            <span className="px-1.5 py-0.2 bg-negative-soft text-negative rounded-full text-[10px] font-sans">
              {activeBreachCount}
            </span>
          )}
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('alerts')}
          className={`pb-2.5 font-medium transition flex items-center gap-1.5 ${
            activeTab === 'alerts'
              ? 'border-b-2 border-indigo-500 text-brand font-bold'
              : 'text-muted hover:text-secondary'
          }`}
        >
          <span>Alerts Feed</span>
          {unacknowledgedAlertCount > 0 && (
            <span className="px-1.5 py-0.2 bg-warning-soft text-warning rounded-full text-[10px] font-sans">
              {unacknowledgedAlertCount}
            </span>
          )}
        </button>
      </div>

      {/* Main Content Area */}
      {(activeTab === 'all' || activeTab === 'breaches') && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs uppercase font-sans  text-muted">
              Active limit breaches
            </h2>
          </div>
          <ActiveBreachSummary summary={breachSummary} loading={loading} />
          <ActiveBreachTable
            breaches={breaches}
            loading={loading}
            onSelectBreach={(b) => {
              let utilNum: number = 0;
              if (b.utilization_pct !== undefined && b.utilization_pct !== null) {
                utilNum = b.utilization_pct;
              } else if (b.utilization !== undefined && b.utilization !== null) {
                const raw = Number(b.utilization);
                utilNum = raw <= 5.0 ? raw * 100 : raw;
              }
              const utilText = utilNum ? `${utilNum.toFixed(1)}%` : '—';
              setBannerMessage({
                text: `Selected Breach: ${b.rule_name || b.risk_limit_id || b.breach_id} (${b.breach_id}) — Utilization: ${utilText}`,
                type: 'info',
              });
            }}
            onAcknowledgeBreach={handleAcknowledgeBreach}
          />
        </section>
      )}

      {(activeTab === 'all' || activeTab === 'alerts') && (
        <section className="space-y-3 pt-2">
          <div className="flex items-center justify-between">
            <h2 className="text-xs uppercase font-sans  text-muted">
              Recent alerts
            </h2>
          </div>
          <RecentAlertSummary summary={alertSummary} loading={loading} />
          <RecentAlertFeed
            alerts={alertFeed}
            loading={loading}
            selectedAlertId={selectedAlertId}
            onSelectAlert={handleSelectAlert}
            onQuickAcknowledge={(alertId) => handleAcknowledgeAlert(alertId)}
          />
        </section>
      )}

      <UpstoxBrokerPanel mode="risk" />

      {/* Detail Drawer */}
      <AlertDetailDrawer
        alert={selectedAlertDetail}
        historyEvents={alertHistory}
        loading={historyLoading}
        onClose={() => setSelectedAlertDetail(null)}
        onAcknowledge={handleAcknowledgeAlert}
        onAssign={handleAssignAlert}
        onCloseAlert={handleCloseAlert}
        onReopen={handleReopenAlert}
      />
    </div>
  );
};

export default AlertsDashboardPage;
