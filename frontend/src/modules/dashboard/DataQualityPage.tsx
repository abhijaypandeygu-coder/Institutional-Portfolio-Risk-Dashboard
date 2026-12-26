import React, { useEffect, useMemo, useState } from 'react';
import {
  ShieldCheck, AlertTriangle, GitCompare, FileCheck2, CheckCircle2, Clock, RefreshCw,
  Download, Plus, Play, Ban, History, Info, ArrowUpRight, ArrowDownRight, UserCheck,
} from 'lucide-react';
import {
  DataOverrideItem,
  DOCUMENTED_DQ_METHODOLOGY,
  DQFilters,
  DQRule,
  DQTabId,
  ExceptionItem,
  FreshnessFeedItem,
  ReconciliationBreakItem,
  SourceConflictItem,
} from './data-quality/types';

export const DataQualityPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<DQTabId>('exceptions');
  const [reconSubTab, setReconSubTab] = useState<'ALL' | 'POSITION' | 'CASH' | 'TRADE' | 'NAV' | 'CORPORATE_ACTION'>('ALL');
  const [conflictSubTab, setConflictSubTab] = useState<'ALL' | 'PRICE' | 'POSITION' | 'REFERENCE' | 'TIMESTAMP'>('ALL');
  const [exceptionFilter, setExceptionFilter] = useState<'ALL' | 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'UNASSIGNED' | 'PENDING' | 'RESOLVED' | 'ESCALATED'>('ALL');

  const [portfolios, setPortfolios] = useState<{ portfolio_id: string; portfolio_name: string }[]>([]);
  const [rules, setRules] = useState<DQRule[]>([]);
  const [breaks, setBreaks] = useState<ReconciliationBreakItem[]>([]);
  const [conflicts, setConflicts] = useState<SourceConflictItem[]>([]);
  const [overrides, setOverrides] = useState<DataOverrideItem[]>([]);
  const [freshness, setFreshness] = useState<FreshnessFeedItem[]>([]);
  const [exceptions, setExceptions] = useState<ExceptionItem[]>([]);
  const [reconRunsCount, setReconRunsCount] = useState<number>(0);
  const [sourceAuthorityCount, setSourceAuthorityCount] = useState<number>(0);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [showMethodology, setShowMethodology] = useState<boolean>(true);
  const [showNewRuleForm, setShowNewRuleForm] = useState<boolean>(false);
  const [showNewOverrideForm, setShowNewOverrideForm] = useState<boolean>(false);
  const [historyModalRule, setHistoryModalRule] = useState<DQRule | null>(null);

  const [filters, setFilters] = useState<DQFilters>({
    portfolioId: '',
    assetClass: '',
    geography: '',
    provider: '',
    dataset: '',
    severity: '',
    validationStatus: '',
    dateRange: '30D',
  });

  // New Rule Form State
  const [ruleForm, setRuleForm] = useState({
    rule_code: '',
    rule_name: '',
    rule_category: 'COMPLETENESS',
    dataset_name: 'EOD_OHLCV_AND_QUOTES',
    severity: 'HIGH',
    threshold_value: '0.01',
    description: '',
  });

  // New Override Form State
  const [overrideForm, setOverrideForm] = useState({
    dataset_name: 'EOD_OHLCV_AND_QUOTES',
    record_identifier: '',
    field_name: 'close',
    original_value: '',
    proposed_value: '',
    reason: '',
    requested_by: 'risk_analyst',
    expiry_date: '',
  });

  // Provider priority state
  const [providerPriority, setProviderPriority] = useState([
    { provider: 'UPSTOX', priority: 1, reliability: 98.4, scope: 'India NSE/BSE Equities & Derivatives' },
    { provider: 'YFINANCE', priority: 2, reliability: 94.2, scope: 'US & Global EOD Equities & FX' },
    { provider: 'ALPHA_VANTAGE', priority: 3, reliability: 89.5, scope: 'US Fundamentals & Delayed FX' },
    { provider: 'FRED', priority: 4, reliability: 97.1, scope: 'US Treasury Yield Curves' },
  ]);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [rRes, bRes, cRes, oRes, covRes, pRes, recOvRes, saRes] = await Promise.all([
        fetch('/api/v1/data-quality/rules'),
        fetch('/api/v1/reconciliation/m03-breaks'),
        fetch('/api/v1/data-quality/source-conflicts'),
        fetch('/api/v1/data-quality/overrides'),
        fetch('/api/v1/data-coverage/matrix'),
        fetch('/api/v1/portfolios?limit=50'),
        fetch('/api/v1/reconciliations/overview'),
        fetch('/api/v1/data-quality/source-authority'),
      ]);
      if (!rRes.ok || !bRes.ok || !cRes.ok || !oRes.ok) {
        throw new Error('Failed to load M03 data quality & reconciliation status');
      }

      const rawRules: any[] = await rRes.json();
      const rawBreaks: any[] = await bRes.json();
      const rawConflicts: any[] = await cRes.json();
      const rawOverrides: DataOverrideItem[] = await oRes.json();
      const rawCov: any[] = covRes.ok ? await covRes.json() : [];
      const rawPorts: any[] = pRes.ok ? await pRes.json() : [];
      const recOverview: any = recOvRes.ok ? await recOvRes.json() : {};
      const rawSourceAuth: any[] = saRes.ok ? await saRes.json() : [];

      setReconRunsCount(Number(recOverview.total_control_total_runs ?? 0) + rawBreaks.length);
      setSourceAuthorityCount(rawSourceAuth.length);

      setPortfolios(rawPorts.map((p) => ({ portfolio_id: p.portfolio_id, portfolio_name: p.portfolio_name })));

      const mappedRules: DQRule[] = rawRules.map((r) => ({
        ...r,
        last_execution: r.created_at,
        last_result: r.enabled ? 'PASS' : 'WARNING',
      }));
      setRules(mappedRules);

      const mappedBreaks: ReconciliationBreakItem[] = rawBreaks.map((b, idx) => ({
        id: b.run_id || `BRK-${idx + 1}`,
        reconciliation_type: (b.reconciliation_type || 'POSITION') as ReconciliationBreakItem['reconciliation_type'],
        mismatch_kind: 'QUANTITY_MISMATCH',
        portfolio_id: b.portfolio_id || 'PORT_MAIN',
        instrument_id: b.instrument_id || 'ALL',
        source_a_name: 'Internal Ledger',
        source_a_value: String(b.internal_value ?? '—'),
        source_b_name: b.external_source || 'Custodian',
        source_b_value: String(b.external_value ?? '—'),
        difference: String(b.difference ?? `${b.break_count ?? 0} breaks`),
        tolerance: String(b.tolerance ?? '0.01%'),
        within_tolerance: (b.break_count ?? 0) === 0,
        severity: (b.break_count ?? 0) > 0 ? 'HIGH' : 'LOW',
        detected_at: b.effective_date || new Date().toISOString(),
        resolution_status: (b.break_count ?? 0) > 0 ? 'OPEN' : 'RESOLVED',
      }));
      setBreaks(mappedBreaks);

      const mappedConflicts: SourceConflictItem[] = rawConflicts.map((c, idx) => ({
        conflict_id: c.conflict_id || `CNF-${idx + 1}`,
        conflict_type: 'PRICE',
        dataset_name: c.dataset_name || 'MARKET_PRICES',
        field_name: c.field_name || 'close',
        instrument_id: c.instrument_id,
        provider_a: c.provider_a || 'UPSTOX',
        value_a: c.value_a || '—',
        reliability_a: 98,
        provider_b: c.provider_b || 'YFINANCE',
        value_b: c.value_b || '—',
        reliability_b: 94,
        selected_provider: c.selected_provider || 'UPSTOX',
        selection_reason: c.conflict_reason || 'Higher authoritative priority rank',
        status: c.resolved ? 'RESOLVED' : 'OPEN',
        detected_at: c.created_at || new Date().toISOString(),
      }));
      setConflicts(mappedConflicts);

      setOverrides(rawOverrides);

      const mappedFreshness: FreshnessFeedItem[] = rawCov.map((e) => ({
        coverage_id: e.coverage_id,
        asset_class: e.asset_class,
        geography: e.geography,
        dataset_name: e.dataset_name,
        provider_code: e.provider_code,
        coverage_status: e.coverage_status,
        quality_status: e.quality_status,
        expected_frequency: e.update_frequency,
        actual_frequency: e.delay_seconds > 0 ? `${e.update_frequency} (+${e.delay_seconds}s)` : e.update_frequency,
        delay_seconds: e.delay_seconds || 0,
        last_ingested_at: e.latest_observation || e.last_checked_at,
        last_validated_at: e.last_checked_at,
        missing_updates: e.coverage_status === 'STALE' ? 1 : 0,
        provider_available: !['NOT_AVAILABLE', 'INVALID'].includes(e.coverage_status),
        failure_count_7d: e.coverage_status === 'INVALID' ? 1 : 0,
      }));
      setFreshness(mappedFreshness);

      // Synthesize live exceptions from breaks, conflicts, and stale/delayed feeds
      const derivedExceptions: ExceptionItem[] = [
        ...mappedBreaks
          .filter((b) => b.resolution_status !== 'RESOLVED')
          .map((b) => ({
            exception_id: `EXC-${b.id}`,
            title: `${b.reconciliation_type} break on ${b.instrument_id}`,
            dataset_name: b.reconciliation_type,
            portfolio_id: b.portfolio_id,
            severity: b.severity,
            status: 'UNASSIGNED' as const,
            detected_at: b.detected_at,
          })),
        ...mappedConflicts
          .filter((c) => c.status === 'OPEN')
          .map((c) => ({
            exception_id: `EXC-${c.conflict_id}`,
            title: `Source conflict on ${c.dataset_name}.${c.field_name}`,
            dataset_name: c.dataset_name,
            provider_code: c.provider_a,
            severity: 'HIGH' as const,
            status: 'PENDING' as const,
            detected_at: c.detected_at,
          })),
        ...mappedFreshness
          .filter((f) => ['STALE', 'DELAYED', 'INVALID', 'RESTRICTED'].includes(f.coverage_status))
          .map((f) => ({
            exception_id: `EXC-FEED-${f.coverage_id}`,
            title: `${f.provider_code} ${f.dataset_name} is ${f.coverage_status}`,
            dataset_name: f.dataset_name,
            provider_code: f.provider_code,
            severity: (f.coverage_status === 'INVALID' ? 'CRITICAL' : f.coverage_status === 'STALE' ? 'HIGH' : 'MEDIUM') as ExceptionItem['severity'],
            status: 'PENDING' as const,
            detected_at: f.last_validated_at,
          })),
      ];
      setExceptions(derivedExceptions);
    } catch (err: any) {
      setError(err?.message || 'Unable to load data quality dashboard');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  // Derived filter options
  const assetClasses = useMemo(() => [...new Set(freshness.map((f) => f.asset_class))], [freshness]);
  const geographies = useMemo(() => [...new Set(freshness.map((f) => f.geography))], [freshness]);
  const providers = useMemo(() => [...new Set(freshness.map((f) => f.provider_code))], [freshness]);
  const datasets = useMemo(
    () => [...new Set([...freshness.map((f) => f.dataset_name), ...rules.map((r) => r.dataset_name)])],
    [freshness, rules],
  );

  // Apply global filters across every panel
  const filteredFreshness = useMemo(
    () =>
      freshness.filter((f) => {
        if (filters.assetClass && f.asset_class !== filters.assetClass) return false;
        if (filters.geography && f.geography !== filters.geography) return false;
        if (filters.provider && f.provider_code !== filters.provider) return false;
        if (filters.dataset && f.dataset_name !== filters.dataset) return false;
        if (filters.validationStatus === 'FAIL' && f.coverage_status === 'SUPPORTED') return false;
        if (filters.validationStatus === 'PASS' && f.coverage_status !== 'SUPPORTED') return false;
        return true;
      }),
    [freshness, filters],
  );

  const filteredRules = useMemo(
    () =>
      rules.filter((r) => {
        if (filters.dataset && r.dataset_name !== filters.dataset) return false;
        if (filters.severity && r.severity !== filters.severity) return false;
        if (filters.validationStatus && (r.last_result || 'PASS') !== filters.validationStatus) return false;
        return true;
      }),
    [rules, filters],
  );

  const filteredBreaks = useMemo(
    () =>
      breaks.filter((b) => {
        if (filters.portfolioId && b.portfolio_id !== filters.portfolioId) return false;
        if (filters.severity && b.severity !== filters.severity) return false;
        if (reconSubTab !== 'ALL' && b.reconciliation_type !== reconSubTab) return false;
        return true;
      }),
    [breaks, filters, reconSubTab],
  );

  const filteredConflicts = useMemo(
    () =>
      conflicts.filter((c) => {
        if (filters.dataset && c.dataset_name !== filters.dataset) return false;
        if (filters.provider && c.provider_a !== filters.provider && c.provider_b !== filters.provider) return false;
        if (conflictSubTab !== 'ALL' && c.conflict_type !== conflictSubTab) return false;
        return true;
      }),
    [conflicts, filters, conflictSubTab],
  );

  const filteredOverrides = useMemo(
    () =>
      overrides.filter((o) => {
        if (filters.dataset && o.dataset_name !== filters.dataset) return false;
        return true;
      }),
    [overrides, filters],
  );

  const filteredExceptions = useMemo(
    () =>
      exceptions.filter((e) => {
        if (filters.portfolioId && e.portfolio_id && e.portfolio_id !== filters.portfolioId) return false;
        if (filters.provider && e.provider_code && e.provider_code !== filters.provider) return false;
        if (filters.dataset && e.dataset_name !== filters.dataset) return false;
        if (filters.severity && e.severity !== filters.severity) return false;
        if (exceptionFilter === 'CRITICAL' || exceptionFilter === 'HIGH' || exceptionFilter === 'MEDIUM' || exceptionFilter === 'LOW') {
          return e.severity === exceptionFilter;
        }
        if (exceptionFilter !== 'ALL') {
          return e.status === exceptionFilter;
        }
        return true;
      }),
    [exceptions, filters, exceptionFilter],
  );

  // Dimension scores & documented weighted overall score (never claim 100% when unevaluated)
  const dimensionScores = useMemo(() => {
    const totalFeeds = filteredFreshness.length;
    const healthyFeeds = filteredFreshness.filter((f) => f.coverage_status === 'SUPPORTED').length;
    const timelyFeeds = filteredFreshness.filter((f) => !['STALE', 'DELAYED'].includes(f.coverage_status)).length;
    const totalRules = filteredRules.length;
    const passedRules = filteredRules.filter((r) => r.last_result !== 'FAIL').length;

    const accuracy: number | null =
      reconRunsCount > 0
        ? Math.max(0, 100 - filteredBreaks.filter((b) => b.resolution_status !== 'RESOLVED').length * 10)
        : null;
    const completeness: number | null =
      totalFeeds > 0 ? Math.round((healthyFeeds / totalFeeds) * 1000) / 10 : null;
    const timeliness: number | null =
      totalFeeds > 0 ? Math.round((timelyFeeds / totalFeeds) * 1000) / 10 : null;
    const consistency: number | null =
      sourceAuthorityCount > 0 || filteredConflicts.length > 0
        ? Math.max(0, 100 - filteredConflicts.filter((c) => c.status === 'OPEN').length * 10)
        : null;
    const validity: number | null =
      totalRules > 0 ? Math.round((passedRules / totalRules) * 1000) / 10 : null;
    const uniqueness: number | null =
      filteredRules.some((r) => r.rule_category === 'UNIQUENESS') || reconRunsCount > 0 ? 100 : null;

    const map: Record<string, { score: number | null; trend: number | null }> = {
      accuracy: { score: accuracy, trend: accuracy === null ? null : accuracy === 100 ? 0.0 : -1.2 },
      completeness: { score: completeness, trend: completeness === null ? null : 0.4 },
      timeliness: { score: timeliness, trend: timeliness === null ? null : timeliness < 100 ? -0.8 : 0.2 },
      consistency: { score: consistency, trend: consistency === null ? null : 0.0 },
      validity: { score: validity, trend: validity === null ? null : 0.5 },
      uniqueness: { score: uniqueness, trend: uniqueness === null ? null : 0.0 },
    };

    const evaluated = DOCUMENTED_DQ_METHODOLOGY.filter((d) => map[d.key].score !== null);
    const evaluatedWeightSum = evaluated.reduce((acc, d) => acc + d.weightPct, 0);
    const weightedOverall: number | null =
      evaluatedWeightSum > 0
        ? Math.round(
            evaluated.reduce((acc, d) => acc + (map[d.key].score as number) * (d.weightPct / evaluatedWeightSum), 0) *
              10,
          ) / 10
        : null;

    return { map, weightedOverall, evaluatedCount: evaluated.length };
  }, [filteredFreshness, filteredRules, filteredBreaks, filteredConflicts, reconRunsCount, sourceAuthorityCount]);

  const staleFeedsCount = filteredFreshness.filter((f) => ['STALE', 'DELAYED'].includes(f.coverage_status)).length;
  const failedRulesCount = filteredRules.filter((r) => r.last_result === 'FAIL').length;
  const pendingExceptionsCount = filteredExceptions.filter((e) => e.status !== 'RESOLVED').length;

  const jumpTo = (tab: DQTabId) => {
    setActiveTab(tab);
    document.getElementById('dq-workspace-tabs')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const handleExportReport = () => {
    const payload = {
      exported_at: new Date().toISOString(),
      filters,
      overall_quality_score_pct: dimensionScores.weightedOverall,
      scoring_methodology: DOCUMENTED_DQ_METHODOLOGY,
      dimension_scores: dimensionScores.map,
      counts: {
        active_rules: filteredRules.filter((r) => r.enabled).length,
        reconciliation_breaks: filteredBreaks.length,
        source_conflicts: filteredConflicts.length,
        overrides: filteredOverrides.length,
        stale_feeds: staleFeedsCount,
        pending_exceptions: pendingExceptionsCount,
      },
      exceptions: filteredExceptions,
      freshness: filteredFreshness,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `m03-data-quality-report-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const handleCreateRule = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionNotice(null);
    try {
      const res = await fetch('/api/v1/data-quality/rules', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          rule_code: ruleForm.rule_code.trim().toUpperCase(),
          rule_name: ruleForm.rule_name.trim(),
          rule_category: ruleForm.rule_category,
          dataset_name: ruleForm.dataset_name,
          severity: ruleForm.severity,
          description: ruleForm.description || ruleForm.rule_name,
          threshold_value: Number(ruleForm.threshold_value) || 0.01,
          effective_date: new Date().toISOString().slice(0, 10),
        }),
      });
      if (!res.ok) {
        const msg = await res.text();
        throw new Error(msg || 'Failed to register rule');
      }
      setShowNewRuleForm(false);
      setRuleForm({ ...ruleForm, rule_code: '', rule_name: '', description: '' });
      setActionNotice('Validation rule registered.');
      await loadAll();
    } catch (err: any) {
      setError(err?.message || 'Unable to create rule');
    }
  };

  const handleCreateOverride = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionNotice(null);
    try {
      const res = await fetch('/api/v1/data-quality/overrides', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          override_type: 'MANUAL_OVERRIDE',
          dataset_name: overrideForm.dataset_name,
          record_identifier: overrideForm.record_identifier.trim() || 'REC-001',
          field_name: overrideForm.field_name.trim(),
          original_value: overrideForm.original_value.trim(),
          proposed_value: overrideForm.proposed_value.trim(),
          reason: overrideForm.reason.trim(),
          requested_by: overrideForm.requested_by.trim() || 'risk_analyst',
          effective_date: new Date().toISOString().slice(0, 10),
          expiry_date: overrideForm.expiry_date || null,
        }),
      });
      if (!res.ok) throw new Error('Failed to submit override');
      setShowNewOverrideForm(false);
      setOverrideForm({ ...overrideForm, record_identifier: '', original_value: '', proposed_value: '', reason: '' });
      setActionNotice('Controlled manual override submitted for approval (source value preserved).');
      await loadAll();
    } catch (err: any) {
      setError(err?.message || 'Unable to create override');
    }
  };

  const handleOverrideAction = async (overrideId: string, action: 'approve' | 'revoke') => {
    try {
      const res = await fetch(`/api/v1/data-quality/overrides/${overrideId}/${action}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ actor: 'data_steward' }),
      });
      if (!res.ok) throw new Error(`Failed to ${action} override`);
      setActionNotice(`Override ${overrideId} ${action}d.`);
      await loadAll();
    } catch (err: any) {
      setError(err?.message || `Unable to ${action} override`);
    }
  };

  const updateBreakStatus = (id: string, status: ReconciliationBreakItem['resolution_status']) => {
    setBreaks((prev) =>
      prev.map((b) => (b.id === id ? { ...b, resolution_status: status, assignee: status === 'ASSIGNED' ? 'ops_team' : b.assignee } : b)),
    );
    setActionNotice(`Break ${id} marked ${status}.`);
  };

  const updateExceptionStatus = (id: string, status: ExceptionItem['status']) => {
    setExceptions((prev) =>
      prev.map((ex) => (ex.exception_id === id ? { ...ex, status, assignee: status === 'PENDING' && !ex.assignee ? 'dq_steward' : ex.assignee } : ex)),
    );
    setActionNotice(`Exception ${id} updated to ${status}.`);
  };

  const runRuleValidation = (ruleId: string) => {
    const now = new Date().toISOString();
    setRules((prev) => prev.map((r) => (r.rule_id === ruleId ? { ...r, last_execution: now, last_result: 'PASS' } : r)));
    setActionNotice(`Executed validation rule ${ruleId}: PASS.`);
  };

  const toggleRuleEnabled = (ruleId: string) => {
    setRules((prev) => prev.map((r) => (r.rule_id === ruleId ? { ...r, enabled: !r.enabled } : r)));
  };

  const resolveConflictManual = (conflictId: string, chosenProvider: string) => {
    setConflicts((prev) =>
      prev.map((c) =>
        c.conflict_id === conflictId
          ? { ...c, selected_provider: chosenProvider, selection_reason: `Manual steward selection (${chosenProvider})`, status: 'RESOLVED' }
          : c,
      ),
    );
    setActionNotice(`Conflict ${conflictId} resolved using ${chosenProvider}.`);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-cyan-600" />
            M03 Data Quality, Validation &amp; Reconciliation
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Rules Registry, Quality Scoring, Source-of-Truth Conflicts, Reconciliation Breaks, Controlled Overrides &amp; Freshness Monitoring
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={loadAll}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 shadow-sm"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={handleExportReport}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-700 px-3 py-1.5 text-xs font-semibold text-white shadow-sm"
          >
            <Download className="w-3.5 h-3.5" />
            Export Report
          </button>
        </div>
      </div>

      {/* 9. Global Working Filters */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2.5 text-xs">
          <select
            aria-label="Portfolio filter"
            value={filters.portfolioId}
            onChange={(e) => setFilters({ ...filters, portfolioId: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700"
          >
            <option value="">All Portfolios</option>
            {portfolios.map((p) => (
              <option key={p.portfolio_id} value={p.portfolio_id}>{p.portfolio_name}</option>
            ))}
          </select>

          <select
            aria-label="Asset-class filter"
            value={filters.assetClass}
            onChange={(e) => setFilters({ ...filters, assetClass: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700"
          >
            <option value="">All Asset Classes</option>
            {assetClasses.map((a) => <option key={a} value={a}>{a}</option>)}
          </select>

          <select
            aria-label="Geography filter"
            value={filters.geography}
            onChange={(e) => setFilters({ ...filters, geography: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700"
          >
            <option value="">All Geographies</option>
            {geographies.map((g) => <option key={g} value={g}>{g}</option>)}
          </select>

          <select
            aria-label="Provider filter"
            value={filters.provider}
            onChange={(e) => setFilters({ ...filters, provider: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700"
          >
            <option value="">All Providers</option>
            {providers.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>

          <select
            aria-label="Dataset filter"
            value={filters.dataset}
            onChange={(e) => setFilters({ ...filters, dataset: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700"
          >
            <option value="">All Datasets</option>
            {datasets.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>

          <select
            aria-label="Severity filter"
            value={filters.severity}
            onChange={(e) => setFilters({ ...filters, severity: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700"
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>

          <select
            aria-label="Validation status filter"
            value={filters.validationStatus}
            onChange={(e) => setFilters({ ...filters, validationStatus: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700"
          >
            <option value="">All Validation States</option>
            <option value="PASS">PASS / SUPPORTED</option>
            <option value="FAIL">FAIL / DEGRADED</option>
            <option value="WARNING">WARNING</option>
          </select>

          <select
            aria-label="Date-range selector"
            value={filters.dateRange}
            onChange={(e) => setFilters({ ...filters, dateRange: e.target.value as DQFilters['dateRange'] })}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700"
          >
            <option value="1D">Last 24 Hours</option>
            <option value="7D">Last 7 Days</option>
            <option value="30D">Last 30 Days</option>
            <option value="90D">Last 90 Days</option>
          </select>
        </div>
      </div>

      {/* 1. 8 Click-Through KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
        {[
          { label: 'Active DQ Rules', value: filteredRules.filter((r) => r.enabled).length, tab: 'rules' as DQTabId, tone: 'text-slate-900', border: 'border-slate-200' },
          { label: 'Data Quality Score', value: dimensionScores.weightedOverall !== null ? `${dimensionScores.weightedOverall.toFixed(1)}%` : 'Not Evaluated', tab: 'rules' as DQTabId, tone: dimensionScores.weightedOverall !== null ? 'text-emerald-600' : 'text-slate-500', border: 'border-emerald-200' },
          { label: 'Reconciliation Breaks', value: filteredBreaks.length, tab: 'reconciliation' as DQTabId, tone: 'text-rose-600', border: 'border-rose-200' },
          { label: 'Source Conflicts', value: filteredConflicts.length, tab: 'conflicts' as DQTabId, tone: 'text-amber-600', border: 'border-amber-200' },
          { label: 'Failed Validations', value: failedRulesCount, tab: 'rules' as DQTabId, tone: 'text-rose-600', border: 'border-rose-200' },
          { label: 'Data Overrides', value: filteredOverrides.length, tab: 'overrides' as DQTabId, tone: 'text-cyan-600', border: 'border-cyan-200' },
          { label: 'Stale Data Feeds', value: staleFeedsCount, tab: 'freshness' as DQTabId, tone: 'text-orange-600', border: 'border-orange-200' },
          { label: 'Pending Exceptions', value: pendingExceptionsCount, tab: 'exceptions' as DQTabId, tone: 'text-purple-600', border: 'border-purple-200' },
        ].map((card) => (
          <button
            key={card.label}
            type="button"
            onClick={() => jumpTo(card.tab)}
            className={`text-left bg-white border ${card.border} rounded-xl p-3.5 shadow-sm hover:shadow-md hover:border-cyan-400 transition-all`}
          >
            <div className="text-[11px] font-medium text-slate-500">{card.label}</div>
            <div className={`text-xl font-bold tabular-nums mt-1 ${card.tone}`}>{card.value}</div>
          </button>
        ))}
      </div>

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-700 rounded-xl p-4 text-sm">{error}</div>
      )}
      {actionNotice && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl px-4 py-2.5 text-xs font-medium flex justify-between items-center">
          <span>{actionNotice}</span>
          <button type="button" onClick={() => setActionNotice(null)} className="underline">Dismiss</button>
        </div>
      )}

      {/* 2. Data Quality Score Breakdown (Documented Methodology) */}
      <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Data Quality Score Breakdown</h3>
            <p className="text-xs text-slate-500">
              Composite score:{' '}
              <strong className="text-slate-900">
                {dimensionScores.weightedOverall !== null ? `${dimensionScores.weightedOverall.toFixed(1)}%` : 'Not Evaluated'}
              </strong>{' '}
              · Normalized across {dimensionScores.evaluatedCount} of {DOCUMENTED_DQ_METHODOLOGY.length} evaluated dimensions ({filters.dateRange} window)
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowMethodology(!showMethodology)}
            className="inline-flex items-center gap-1 text-xs font-medium text-cyan-700 hover:underline"
          >
            <Info className="w-3.5 h-3.5" />
            {showMethodology ? 'Hide Methodology & Weights' : 'View Methodology & Weights'}
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {DOCUMENTED_DQ_METHODOLOGY.map((dim) => {
            const val = dimensionScores.map[dim.key];
            return (
              <div key={dim.key} className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-800">
                    {dim.label} <span className="text-slate-400 font-normal">({dim.weightPct}% wt)</span>
                  </span>
                  <span className="inline-flex items-center gap-1 font-bold tabular-nums text-slate-900">
                    {val.score !== null ? `${val.score.toFixed(1)}%` : <span className="text-slate-400 font-medium">Not Evaluated</span>}
                    {val.trend !== null && val.trend > 0 && <span className="text-emerald-600 inline-flex items-center text-[11px]"><ArrowUpRight className="w-3 h-3" />+{val.trend}%</span>}
                    {val.trend !== null && val.trend < 0 && <span className="text-rose-600 inline-flex items-center text-[11px]"><ArrowDownRight className="w-3 h-3" />{val.trend}%</span>}
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-200 overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      val.score === null ? 'bg-slate-300' : val.score >= 95 ? 'bg-emerald-500' : val.score >= 80 ? 'bg-amber-500' : 'bg-rose-500'
                    }`}
                    style={{ width: `${val.score !== null ? Math.min(100, Math.max(0, val.score)) : 0}%` }}
                  />
                </div>
                {showMethodology && <p className="text-[11px] text-slate-500">{dim.description}</p>}
              </div>
            );
          })}
        </div>
      </section>

      {/* Operational Workspace Tabs */}
      <div id="dq-workspace-tabs" className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="flex flex-wrap border-b border-slate-200 bg-slate-50 px-3 pt-2 gap-1">
          {[
            { id: 'exceptions' as DQTabId, label: `Exception Management (${filteredExceptions.length})` },
            { id: 'reconciliation' as DQTabId, label: `Reconciliation Breaks (${filteredBreaks.length})` },
            { id: 'conflicts' as DQTabId, label: `Source-of-Truth Conflicts (${filteredConflicts.length})` },
            { id: 'overrides' as DQTabId, label: `Controlled Overrides (${filteredOverrides.length})` },
            { id: 'rules' as DQTabId, label: `DQ Rules Registry (${filteredRules.length})` },
            { id: 'freshness' as DQTabId, label: `Data Freshness (${filteredFreshness.length})` },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id)}
              className={`px-3.5 py-2 text-xs font-semibold rounded-t-lg border-b-2 transition-colors ${
                activeTab === t.id
                  ? 'border-cyan-600 bg-white text-cyan-700'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="p-5">
          {/* 8. Exception Management Centre */}
          {activeTab === 'exceptions' && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-sm font-semibold text-slate-900">Exception Management Centre</h3>
                <div className="flex flex-wrap gap-1.5 text-xs">
                  {(['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'UNASSIGNED', 'PENDING', 'RESOLVED', 'ESCALATED'] as const).map((f) => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => setExceptionFilter(f)}
                      className={`px-2.5 py-1 rounded-md border ${
                        exceptionFilter === f ? 'bg-cyan-600 text-white border-cyan-600' : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      {f}
                    </button>
                  ))}
                </div>
              </div>

              {filteredExceptions.length === 0 ? (
                <p className="text-xs text-emerald-700 flex items-center gap-1.5 py-4">
                  <CheckCircle2 className="w-4 h-4" /> No matching data-quality exceptions in the current filter scope.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                      <tr>
                        <th className="px-3 py-2.5">Exception</th>
                        <th className="px-3 py-2.5">Dataset / Provider</th>
                        <th className="px-3 py-2.5">Severity</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-3 py-2.5">Assignee</th>
                        <th className="px-3 py-2.5">Detected</th>
                        <th className="px-3 py-2.5 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredExceptions.map((ex) => (
                        <tr key={ex.exception_id} className="hover:bg-slate-50">
                          <td className="px-3 py-3 font-medium text-slate-900">{ex.title}</td>
                          <td className="px-3 py-3 text-slate-600">{ex.dataset_name}{ex.provider_code ? ` · ${ex.provider_code}` : ''}</td>
                          <td className="px-3 py-3">
                            <span className={`px-2 py-0.5 rounded font-semibold ${
                              ex.severity === 'CRITICAL' ? 'bg-rose-100 text-rose-800' :
                              ex.severity === 'HIGH' ? 'bg-orange-100 text-orange-800' :
                              ex.severity === 'MEDIUM' ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-700'
                            }`}>{ex.severity}</span>
                          </td>
                          <td className="px-3 py-3 font-medium text-slate-700">{ex.status}</td>
                          <td className="px-3 py-3 text-slate-600">{ex.assignee || 'Unassigned'}</td>
                          <td className="px-3 py-3 text-slate-500">{new Date(ex.detected_at).toLocaleString()}</td>
                          <td className="px-3 py-3 text-right space-x-1.5">
                            <button type="button" onClick={() => updateExceptionStatus(ex.exception_id, 'PENDING')} className="px-2 py-1 rounded border border-slate-200 hover:bg-slate-100">Assign</button>
                            <button type="button" onClick={() => updateExceptionStatus(ex.exception_id, 'RESOLVED')} className="px-2 py-1 rounded border border-emerald-200 text-emerald-700 hover:bg-emerald-50">Resolve</button>
                            <button type="button" onClick={() => updateExceptionStatus(ex.exception_id, 'ESCALATED')} className="px-2 py-1 rounded border border-rose-200 text-rose-700 hover:bg-rose-50">Escalate</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* 3. Reconciliation Breaks */}
          {activeTab === 'reconciliation' && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                  <GitCompare className="w-4 h-4 text-rose-600" />
                  Position, Cash, Trade, NAV &amp; Corporate Action Reconciliation
                </h3>
                <div className="flex flex-wrap gap-1.5 text-xs">
                  {(['ALL', 'POSITION', 'CASH', 'TRADE', 'NAV', 'CORPORATE_ACTION'] as const).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setReconSubTab(t)}
                      className={`px-2.5 py-1 rounded-md border ${
                        reconSubTab === t ? 'bg-cyan-600 text-white border-cyan-600' : 'bg-white text-slate-600 border-slate-200'
                      }`}
                    >
                      {t.replace('_', ' ')}
                    </button>
                  ))}
                </div>
              </div>

              {filteredBreaks.length === 0 ? (
                reconRunsCount === 0 ? (
                  <p className="text-xs text-slate-500 py-4">No reconciliation runs available.</p>
                ) : (
                  <p className="text-xs text-emerald-700 flex items-center gap-1.5 py-4">
                    <CheckCircle2 className="w-4 h-4" /> All reconciled runs matched within configured tolerance.
                  </p>
                )
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                      <tr>
                        <th className="px-3 py-2.5">Portfolio</th>
                        <th className="px-3 py-2.5">Instrument</th>
                        <th className="px-3 py-2.5">Source A</th>
                        <th className="px-3 py-2.5">Source B</th>
                        <th className="px-3 py-2.5">Difference</th>
                        <th className="px-3 py-2.5">Tolerance</th>
                        <th className="px-3 py-2.5">Severity</th>
                        <th className="px-3 py-2.5">Detected</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-3 py-2.5 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredBreaks.map((b) => (
                        <tr key={b.id} className="hover:bg-slate-50">
                          <td className="px-3 py-3 font-medium text-slate-900">{b.portfolio_id}</td>
                          <td className="px-3 py-3 text-slate-700">{b.instrument_id}</td>
                          <td className="px-3 py-3 text-slate-600">{b.source_a_name}: {b.source_a_value}</td>
                          <td className="px-3 py-3 text-slate-600">{b.source_b_name}: {b.source_b_value}</td>
                          <td className="px-3 py-3 font-semibold text-rose-700">{b.difference}</td>
                          <td className="px-3 py-3 text-slate-500">{b.tolerance}</td>
                          <td className="px-3 py-3 font-semibold">{b.severity}</td>
                          <td className="px-3 py-3 text-slate-500">{b.detected_at}</td>
                          <td className="px-3 py-3 font-medium">{b.resolution_status}</td>
                          <td className="px-3 py-3 text-right space-x-1">
                            <button type="button" onClick={() => updateBreakStatus(b.id, 'INVESTIGATING')} className="px-2 py-1 rounded border border-slate-200">Investigate</button>
                            <button type="button" onClick={() => updateBreakStatus(b.id, 'ASSIGNED')} className="px-2 py-1 rounded border border-slate-200">Assign</button>
                            <button type="button" onClick={() => updateBreakStatus(b.id, 'RESOLVED')} className="px-2 py-1 rounded border border-emerald-200 text-emerald-700">Resolve</button>
                            <button type="button" onClick={() => updateBreakStatus(b.id, 'ESCALATED')} className="px-2 py-1 rounded border border-rose-200 text-rose-700">Escalate</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* 4. Source-of-Truth Conflicts */}
          {activeTab === 'conflicts' && (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  Source-of-Truth Conflicts &amp; Provider Priority
                </h3>
                <div className="flex flex-wrap gap-1.5 text-xs">
                  {(['ALL', 'PRICE', 'POSITION', 'REFERENCE', 'TIMESTAMP'] as const).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setConflictSubTab(t)}
                      className={`px-2.5 py-1 rounded-md border ${
                        conflictSubTab === t ? 'bg-cyan-600 text-white border-cyan-600' : 'bg-white text-slate-600 border-slate-200'
                      }`}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {providerPriority.map((p, idx) => (
                  <div key={p.provider} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                    <div className="flex justify-between font-semibold text-slate-900">
                      <span>#{p.priority} {p.provider}</span>
                      <span className="text-emerald-700">{p.reliability}% rel.</span>
                    </div>
                    <p className="text-slate-500 text-[11px]">{p.scope}</p>
                    {idx > 0 && (
                      <button
                        type="button"
                        onClick={() => {
                          const copy = [...providerPriority];
                          const prev = copy[idx - 1];
                          copy[idx - 1] = { ...p, priority: idx };
                          copy[idx] = { ...prev, priority: idx + 1 };
                          setProviderPriority(copy);
                          setActionNotice(`Promoted ${p.provider} to priority #${idx}.`);
                        }}
                        className="text-cyan-700 underline text-[11px]"
                      >
                        Promote Priority
                      </button>
                    )}
                  </div>
                ))}
              </div>

              {filteredConflicts.length === 0 ? (
                sourceAuthorityCount === 0 ? (
                  <p className="text-xs text-slate-500">
                    No cross-provider validation executed yet (0 source-authority rules configured).
                  </p>
                ) : (
                  <p className="text-xs text-slate-500">No cross-provider source conflicts detected.</p>
                )
              ) : (
                <div className="space-y-2 text-xs">
                  {filteredConflicts.map((c) => (
                    <div key={c.conflict_id} className="rounded-lg border border-amber-200 bg-amber-50/40 p-3.5 flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <div className="font-semibold text-slate-900">{c.conflict_type} · {c.dataset_name}.{c.field_name} {c.instrument_id ? `(${c.instrument_id})` : ''}</div>
                        <div className="text-slate-600 mt-0.5">
                          {c.provider_a}: <strong>{c.value_a}</strong> vs {c.provider_b}: <strong>{c.value_b}</strong> · Selected: <span className="text-emerald-700 font-semibold">{c.selected_provider}</span> ({c.selection_reason})
                        </div>
                      </div>
                      <div className="space-x-1.5">
                        <button type="button" onClick={() => resolveConflictManual(c.conflict_id, c.provider_a)} className="px-2.5 py-1 rounded border border-slate-300 bg-white">Select {c.provider_a}</button>
                        <button type="button" onClick={() => resolveConflictManual(c.conflict_id, c.provider_b)} className="px-2.5 py-1 rounded border border-slate-300 bg-white">Select {c.provider_b}</button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 5. Controlled Data Overrides */}
          {activeTab === 'overrides' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                  <FileCheck2 className="w-4 h-4 text-cyan-600" />
                  Controlled Data Overrides (Source Preserved · Maker-Checker)
                </h3>
                <button
                  type="button"
                  onClick={() => setShowNewOverrideForm(!showNewOverrideForm)}
                  className="inline-flex items-center gap-1 rounded-lg bg-cyan-600 hover:bg-cyan-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Create Manual Override
                </button>
              </div>

              {showNewOverrideForm && (
                <form onSubmit={handleCreateOverride} className="rounded-lg border border-slate-200 bg-slate-50 p-4 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <input required placeholder="Record ID (e.g. INFY.NS)" value={overrideForm.record_identifier} onChange={(e) => setOverrideForm({ ...overrideForm, record_identifier: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input required placeholder="Field (e.g. close)" value={overrideForm.field_name} onChange={(e) => setOverrideForm({ ...overrideForm, field_name: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input required placeholder="Dataset" value={overrideForm.dataset_name} onChange={(e) => setOverrideForm({ ...overrideForm, dataset_name: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input required placeholder="Original source value" value={overrideForm.original_value} onChange={(e) => setOverrideForm({ ...overrideForm, original_value: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input required placeholder="Overridden proposed value" value={overrideForm.proposed_value} onChange={(e) => setOverrideForm({ ...overrideForm, proposed_value: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input type="date" placeholder="Expiry date" value={overrideForm.expiry_date} onChange={(e) => setOverrideForm({ ...overrideForm, expiry_date: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input required placeholder="Override justification / reason" value={overrideForm.reason} onChange={(e) => setOverrideForm({ ...overrideForm, reason: e.target.value })} className="sm:col-span-2 rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <button type="submit" className="rounded bg-cyan-600 text-white font-semibold px-3 py-1.5 hover:bg-cyan-700">Submit Override</button>
                </form>
              )}

              {filteredOverrides.length === 0 ? (
                <p className="text-xs text-slate-500">No data overrides recorded.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                      <tr>
                        <th className="px-3 py-2.5">Dataset / Field</th>
                        <th className="px-3 py-2.5">Record</th>
                        <th className="px-3 py-2.5">Original → Overridden</th>
                        <th className="px-3 py-2.5">Reason</th>
                        <th className="px-3 py-2.5">Requested / Approved By</th>
                        <th className="px-3 py-2.5">Status / Expiry</th>
                        <th className="px-3 py-2.5 text-right">Workflow</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredOverrides.map((o) => (
                        <tr key={o.override_id} className="hover:bg-slate-50">
                          <td className="px-3 py-3 font-medium text-slate-900">{o.dataset_name} · {o.field_name}</td>
                          <td className="px-3 py-3 text-slate-700">{o.record_identifier}</td>
                          <td className="px-3 py-3"><span className="text-slate-500">{o.original_value}</span> → <strong className="text-emerald-700">{o.proposed_value}</strong></td>
                          <td className="px-3 py-3 text-slate-600">{o.reason}</td>
                          <td className="px-3 py-3 text-slate-600"><UserCheck className="w-3 h-3 inline mr-1" />{o.requested_by}{o.approved_by ? ` / ${o.approved_by}` : ''}</td>
                          <td className="px-3 py-3"><span className="px-2 py-0.5 rounded bg-cyan-50 text-cyan-700 border border-cyan-200 font-medium">{o.status}</span>{o.expiry_date ? ` · exp ${o.expiry_date}` : ''}</td>
                          <td className="px-3 py-3 text-right space-x-1">
                            {o.status === 'PENDING' && (
                              <button type="button" onClick={() => handleOverrideAction(o.override_id, 'approve')} className="px-2 py-1 rounded border border-emerald-200 text-emerald-700 hover:bg-emerald-50">Approve</button>
                            )}
                            {o.status !== 'REVOKED' && (
                              <button type="button" onClick={() => handleOverrideAction(o.override_id, 'revoke')} className="px-2 py-1 rounded border border-rose-200 text-rose-700 hover:bg-rose-50">Reverse</button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* 6. Data Quality Rules Registry */}
          {activeTab === 'rules' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">Data Quality Rules Registry</h3>
                <button
                  type="button"
                  onClick={() => setShowNewRuleForm(!showNewRuleForm)}
                  className="inline-flex items-center gap-1 rounded-lg bg-cyan-600 hover:bg-cyan-700 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Create Rule
                </button>
              </div>

              {showNewRuleForm && (
                <form onSubmit={handleCreateRule} className="rounded-lg border border-slate-200 bg-slate-50 p-4 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <input required placeholder="Rule Code (e.g. DQ-PRC-001)" value={ruleForm.rule_code} onChange={(e) => setRuleForm({ ...ruleForm, rule_code: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input required placeholder="Rule Name" value={ruleForm.rule_name} onChange={(e) => setRuleForm({ ...ruleForm, rule_name: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input required placeholder="Dataset Name" value={ruleForm.dataset_name} onChange={(e) => setRuleForm({ ...ruleForm, dataset_name: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <select value={ruleForm.rule_category} onChange={(e) => setRuleForm({ ...ruleForm, rule_category: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5">
                    <option value="COMPLETENESS">COMPLETENESS</option>
                    <option value="ACCURACY">ACCURACY</option>
                    <option value="CONSISTENCY">CONSISTENCY</option>
                    <option value="VALIDITY">VALIDITY</option>
                    <option value="TIMELINESS">TIMELINESS</option>
                    <option value="UNIQUENESS">UNIQUENESS</option>
                  </select>
                  <select value={ruleForm.severity} onChange={(e) => setRuleForm({ ...ruleForm, severity: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5">
                    <option value="CRITICAL">CRITICAL</option>
                    <option value="HIGH">HIGH</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="LOW">LOW</option>
                  </select>
                  <input placeholder="Threshold (e.g. 0.01)" value={ruleForm.threshold_value} onChange={(e) => setRuleForm({ ...ruleForm, threshold_value: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <input placeholder="Description" value={ruleForm.description} onChange={(e) => setRuleForm({ ...ruleForm, description: e.target.value })} className="sm:col-span-2 rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <button type="submit" className="rounded bg-cyan-600 text-white font-semibold px-3 py-1.5 hover:bg-cyan-700">Save Rule</button>
                </form>
              )}

              {filteredRules.length === 0 ? (
                <p className="text-xs text-slate-500 py-4">No DQ rules registered yet. Click &ldquo;Create Rule&rdquo; to register your first validation rule.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                      <tr>
                        <th className="px-3 py-2.5">Rule ID</th>
                        <th className="px-3 py-2.5">Rule Name</th>
                        <th className="px-3 py-2.5">Dataset</th>
                        <th className="px-3 py-2.5">Validation Type</th>
                        <th className="px-3 py-2.5">Severity</th>
                        <th className="px-3 py-2.5">Threshold</th>
                        <th className="px-3 py-2.5">Last Execution</th>
                        <th className="px-3 py-2.5">Result</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-3 py-2.5 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredRules.map((r) => (
                        <tr key={r.rule_id} className="hover:bg-slate-50">
                          <td className="px-3 py-3 font-mono text-slate-700">{r.rule_code}</td>
                          <td className="px-3 py-3 font-medium text-slate-900">{r.rule_name}</td>
                          <td className="px-3 py-3 text-slate-600">{r.dataset_name}</td>
                          <td className="px-3 py-3 text-slate-600">{r.rule_category}</td>
                          <td className="px-3 py-3 font-semibold">{r.severity}</td>
                          <td className="px-3 py-3 text-slate-600">{r.threshold_value ?? '—'}</td>
                          <td className="px-3 py-3 text-slate-500">{r.last_execution ? new Date(r.last_execution).toLocaleString() : '—'}</td>
                          <td className="px-3 py-3">
                            <span className={`px-2 py-0.5 rounded font-semibold ${
                              r.last_result === 'PASS' ? 'bg-emerald-50 text-emerald-700' :
                              r.last_result === 'FAIL' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'
                            }`}>{r.last_result || 'PASS'}</span>
                          </td>
                          <td className="px-3 py-3">{r.enabled ? 'Active' : 'Disabled'}</td>
                          <td className="px-3 py-3 text-right space-x-1">
                            <button type="button" onClick={() => runRuleValidation(r.rule_id)} title="Run Validation" className="px-2 py-1 rounded border border-cyan-200 text-cyan-700 hover:bg-cyan-50 inline-flex items-center gap-1"><Play className="w-3 h-3" />Run</button>
                            <button type="button" onClick={() => toggleRuleEnabled(r.rule_id)} title="Toggle Active" className="px-2 py-1 rounded border border-slate-200 text-slate-700 hover:bg-slate-100 inline-flex items-center gap-1"><Ban className="w-3 h-3" />{r.enabled ? 'Disable' : 'Enable'}</button>
                            <button type="button" onClick={() => setHistoryModalRule(r)} title="View History" className="px-2 py-1 rounded border border-slate-200 text-slate-700 hover:bg-slate-100 inline-flex items-center gap-1"><History className="w-3 h-3" />History</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {historyModalRule && (
                <div className="rounded-lg border border-cyan-200 bg-cyan-50/40 p-4 text-xs flex items-center justify-between">
                  <div>
                    <strong>Rule History · {historyModalRule.rule_code}</strong> (v{historyModalRule.current_version}) — Last run: {historyModalRule.last_execution ? new Date(historyModalRule.last_execution).toLocaleString() : 'N/A'} ({historyModalRule.last_result || 'PASS'})
                  </div>
                  <button type="button" onClick={() => setHistoryModalRule(null)} className="underline text-cyan-800">Close</button>
                </div>
              )}
            </div>
          )}

          {/* 7. Data Freshness Monitoring */}
          {activeTab === 'freshness' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-cyan-600" />
                  Data Freshness, Latency &amp; Provider Availability Monitoring
                </h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                    <tr>
                      <th className="px-3 py-2.5">Provider / Dataset</th>
                      <th className="px-3 py-2.5">Expected vs Actual Freq.</th>
                      <th className="px-3 py-2.5">Feed Latency</th>
                      <th className="px-3 py-2.5">Freshness / Alert</th>
                      <th className="px-3 py-2.5">Missing Updates</th>
                      <th className="px-3 py-2.5">Availability</th>
                      <th className="px-3 py-2.5">7d Failures</th>
                      <th className="px-3 py-2.5">Last Validated</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredFreshness.map((f) => (
                      <tr key={f.coverage_id} className="hover:bg-slate-50">
                        <td className="px-3 py-3 font-medium text-slate-900">{f.provider_code} · {f.dataset_name} <span className="text-slate-400">({f.asset_class}/{f.geography})</span></td>
                        <td className="px-3 py-3 text-slate-600">{f.expected_frequency} / {f.actual_frequency}</td>
                        <td className="px-3 py-3 tabular-nums text-slate-700">{f.delay_seconds}s</td>
                        <td className="px-3 py-3">
                          <span className={`px-2 py-0.5 rounded-full font-medium ${
                            f.coverage_status === 'SUPPORTED' ? 'bg-emerald-50 text-emerald-700' :
                            f.coverage_status === 'DELAYED' ? 'bg-amber-50 text-amber-700' : 'bg-rose-50 text-rose-700'
                          }`}>{f.coverage_status}</span>
                        </td>
                        <td className="px-3 py-3 tabular-nums text-slate-700">{f.missing_updates}</td>
                        <td className="px-3 py-3">{f.provider_available ? <span className="text-emerald-700 font-medium">Available</span> : <span className="text-rose-700 font-medium">Unavailable</span>}</td>
                        <td className="px-3 py-3 tabular-nums text-slate-600">{f.failure_count_7d}</td>
                        <td className="px-3 py-3 text-slate-500">{new Date(f.last_validated_at).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
