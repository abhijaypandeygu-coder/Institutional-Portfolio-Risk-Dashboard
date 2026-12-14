import React, { useEffect, useRef, useState } from 'react';
import {
  LayoutDashboard, ShieldAlert, ShieldCheck, ChartNoAxesCombined, FlaskConical, Cable, Database, Scale,
  BarChart3, Coins, Cpu, Landmark, Lock, Activity, CheckCircle2, Compass, BookOpenCheck, Wallet,
  BadgeCheck, Shield, GitBranch, Gauge, Rocket, GitMerge, Search, Command, ChevronDown, ChevronRight,
  PanelLeft, UserRound, type LucideIcon,
} from 'lucide-react';

export type DashboardView =
  | 'overview' | 'alerts' | 'liquidity' | 'stress' | 'providers' | 'coverage' | 'data_quality'
  | 'risk_framework' | 'factor_benchmark' | 'valuation' | 'calculations' | 'governance' | 'security'
  | 'resilience' | 'validation' | 'explainable_ux' | 'methodologies' | 'accounting' | 'ipv_controls'
  | 'controls' | 'risk_models' | 'scale_latency' | 'prod_ops' | 'recon_totals' | 'profile';

type ViewItem = { id: DashboardView; name: string; icon: LucideIcon };
type NavGroup = { id: string; label: string; items: readonly ViewItem[] };

const NAV_GROUPS: readonly NavGroup[] = [
  {
    id: 'workspace',
    label: 'WORKSPACE',
    items: [
      { id: 'overview', name: 'Overview', icon: LayoutDashboard },
      { id: 'alerts', name: 'Risk Alerts', icon: ShieldAlert },
      { id: 'liquidity', name: 'Liquidity', icon: ChartNoAxesCombined },
      { id: 'stress', name: 'Stress Testing', icon: FlaskConical },
      { id: 'accounting', name: 'Accounting & Positions', icon: Wallet },
    ],
  },
  {
    id: 'data_analytics',
    label: 'DATA & ANALYTICS',
    items: [
      { id: 'providers', name: 'Data Feeds', icon: Cable },
      { id: 'coverage', name: 'Data Coverage', icon: Database },
      { id: 'data_quality', name: 'Data Quality', icon: ShieldCheck },
      { id: 'risk_framework', name: 'Risk Framework', icon: Scale },
      { id: 'factor_benchmark', name: 'Factors & Attribution', icon: BarChart3 },
      { id: 'valuation', name: 'Cross-Asset Valuation', icon: Coins },
      { id: 'calculations', name: 'Calculation Engine', icon: Cpu },
      { id: 'explainable_ux', name: 'Explainable Risk & UX', icon: Compass },
    ],
  },
  {
    id: 'governance_controls',
    label: 'GOVERNANCE & CONTROLS',
    items: [
      { id: 'governance', name: 'Governance & Audit', icon: Landmark },
      { id: 'security', name: 'Enterprise Security', icon: Lock },
      { id: 'validation', name: 'Testing & Validation', icon: CheckCircle2 },
      { id: 'methodologies', name: 'Formal Methodologies', icon: BookOpenCheck },
      { id: 'ipv_controls', name: 'IPV & Price Controls', icon: BadgeCheck },
      { id: 'controls', name: 'Institutional Controls', icon: Shield },
      { id: 'risk_models', name: 'Risk-Model Governance', icon: GitBranch },
    ],
  },
  {
    id: 'operations',
    label: 'OPERATIONS',
    items: [
      { id: 'resilience', name: 'Operational Resilience', icon: Activity },
      { id: 'scale_latency', name: 'Scale & Latency', icon: Gauge },
      { id: 'prod_ops', name: 'Production Ops', icon: Rocket },
      { id: 'recon_totals', name: 'Control Totals & Recon', icon: GitMerge },
    ],
  },
];

const views: readonly ViewItem[] = [
  ...NAV_GROUPS.flatMap(g => g.items),
  { id: 'profile', name: 'Personal profile', icon: UserRound },
];

type Props = {
  view: DashboardView;
  onView: (v: DashboardView) => void;
  portfolio: string;
  onPortfolio: (id: string) => void;
  portfolios: { portfolio_id: string; portfolio_name: string }[];
  onSearch: () => void;
  children: React.ReactNode;
};

export function AppShell({ view, onView, portfolio, onPortfolio, portfolios, onSearch, children }: Props) {
  const mobileNav = useRef<HTMLDetailsElement>(null);
  const [menuFilter, setMenuFilter] = useState('');
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({});
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  useEffect(() => { window.scrollTo(0, 0); }, [view]);

  const toggleGroup = (id: string) => {
    setOpenGroups(prev => ({ ...prev, [id]: !prev[id] }));
  };

  const q = menuFilter.trim().toLowerCase();

  const renderGroupedNavigation = (close?: () => void) => (
    <nav aria-label="Dashboard views" className="space-y-1.5">
      {NAV_GROUPS.map(group => {
        const filteredItems = q
          ? group.items.filter(item => item.name.toLowerCase().includes(q) || group.label.toLowerCase().includes(q))
          : group.items;
        if (q && filteredItems.length === 0) return null;
        const isOpen = q ? true : Boolean(openGroups[group.id]);

        return (
          <div key={group.id}>
            <button
              type="button"
              aria-expanded={isOpen}
              onClick={() => toggleGroup(group.id)}
              className="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-[11px] font-semibold tracking-wider text-secondary hover:bg-canvas hover:text-ink transition-colors"
            >
              <span>{group.label}</span>
              {isOpen ? <ChevronDown className="size-3.5 text-muted" /> : <ChevronRight className="size-3.5 text-muted" />}
            </button>

            {isOpen && (
              <div className="mt-0.5 space-y-0.5 pl-1">
                {filteredItems.map(v => (
                  <button
                    type="button"
                    key={v.id}
                    data-section={v.id}
                    className={`workspace-link ${view === v.id ? 'bg-brand-soft text-brand font-semibold' : ''}`}
                    aria-current={view === v.id ? 'page' : undefined}
                    onClick={() => { onView(v.id); close?.(); }}
                  >
                    <span className="workspace-glyph"><v.icon aria-hidden="true" size={16} strokeWidth={2} /></span>
                    <span className="truncate">{v.name}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </nav>
  );

  return (
    <div data-section={view} className="app-shell min-h-dvh bg-canvas text-ink">
      <a className="ui-skip-link rounded-lg bg-brand px-4 py-3 text-sm text-white" href="#main-content">Skip to content</a>

      <aside
        className={`app-sidebar hidden lg:flex flex-col ${sidebarCollapsed ? '!w-16 !px-2 items-center' : ''}`}
        aria-label="Workspace sidebar"
      >
        <div className={`mb-5 flex items-center ${sidebarCollapsed ? 'justify-center' : 'justify-between'} w-full px-1`}>
          <button
            type="button"
            onClick={() => onView('overview')}
            className="flex items-center gap-2.5 rounded-xl text-left"
          >
            <span className="brand-tile"><ChartNoAxesCombined aria-hidden="true" size={20} strokeWidth={2} /></span>
            {!sidebarCollapsed && <span className="text-lg font-semibold tracking-tight text-ink">FinSight</span>}
          </button>
          {!sidebarCollapsed && (
            <button
              type="button"
              onClick={() => setSidebarCollapsed(true)}
              aria-label="Collapse sidebar"
              className="rounded-lg p-1.5 text-muted hover:bg-canvas hover:text-ink transition-colors"
              title="Collapse sidebar"
            >
              <PanelLeft className="size-4" />
            </button>
          )}
        </div>

        {sidebarCollapsed ? (
          <button
            type="button"
            onClick={() => setSidebarCollapsed(false)}
            aria-label="Expand sidebar"
            className="rounded-lg p-2 text-muted hover:bg-canvas hover:text-ink transition-colors"
            title="Expand sidebar"
          >
            <PanelLeft className="size-4" />
          </button>
        ) : (
          <>
            <div className="mb-4 flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1.5 focus-within:border-brand transition-colors">
              <Search className="size-3.5 text-muted shrink-0" />
              <input
                type="text"
                value={menuFilter}
                onChange={e => setMenuFilter(e.target.value)}
                aria-label="Filter menu"
                placeholder="Filter menu..."
                className="min-w-0 flex-1 bg-transparent text-xs text-ink placeholder:text-muted focus:outline-none"
              />
              <button
                type="button"
                onClick={onSearch}
                title="Open command palette (⌘K)"
                className="inline-flex items-center gap-0.5 rounded border border-line bg-canvas px-1.5 py-0.5 text-[10px] font-medium text-muted hover:text-ink shrink-0"
              >
                <Command className="size-2.5" />K
              </button>
            </div>

            <div className="flex-1 overflow-y-auto pr-0.5">
              {renderGroupedNavigation()}
            </div>

            <div className="mt-auto border-t border-line pt-4 space-y-3">
              <button
                type="button"
                onClick={() => onView('profile')}
                aria-current={view === 'profile' ? 'page' : undefined}
                className={`flex w-full items-center gap-2.5 rounded-xl px-2 py-1.5 text-left text-xs font-medium transition-colors ${
                  view === 'profile' ? 'bg-brand-soft text-brand font-semibold' : 'text-ink hover:bg-canvas'
                }`}
              >
                <span className="flex size-7 items-center justify-center rounded-full bg-blue-50 text-brand shrink-0">
                  <UserRound className="size-3.5" aria-hidden="true" />
                </span>
                <span>Personal profile</span>
              </button>

              <div className="rounded-xl border border-line bg-canvas/70 p-3">
                <span className="flex items-center gap-2 text-xs font-semibold text-ink">
                  <span className="size-2 rounded-full bg-emerald-600" />
                  Local workspace
                </span>
                <p className="mt-1 text-[11px] leading-relaxed text-muted">
                  Portfolio analytics and risk intelligence.
                </p>
              </div>
            </div>
          </>
        )}
      </aside>

      <div className="app-workspace min-w-0">
        <header className="app-toolbar flex flex-wrap items-center justify-between gap-3 border-b border-line bg-canvas px-4 py-4 sm:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <details ref={mobileNav} className="relative lg:hidden">
              <summary aria-label="Open navigation" className="list-none rounded-lg border border-line bg-surface p-2.5"><PanelLeft className="size-4" /></summary>
              <div className="absolute left-0 top-12 z-40 w-64 rounded-2xl border border-line bg-surface p-3 shadow-lg">
                {renderGroupedNavigation(() => {
                  mobileNav.current?.removeAttribute('open');
                  mobileNav.current?.querySelector<HTMLElement>('summary')?.focus();
                })}
              </div>
            </details>
            <div className="hidden items-center gap-2 text-sm sm:flex">
              <span className="text-muted">Workspace</span>
              <span className="text-line-strong">/</span>
              <span className="font-medium">{views.find(v => v.id === view)?.name}</span>
            </div>
            <span className="text-base font-semibold sm:hidden">FinSight</span>
          </div>
          <div className="flex min-w-0 max-w-full flex-wrap items-center gap-2 sm:gap-3">
            <label className="relative block min-w-0">
              <span className="sr-only">Select active portfolio</span>
              <select
                value={portfolio}
                onChange={e => onPortfolio(e.target.value)}
                className="max-w-48 appearance-none rounded-lg border border-line bg-surface py-2.5 pl-3 pr-8 text-xs font-medium text-secondary sm:max-w-56"
              >
                {portfolios.map(p => <option key={p.portfolio_id} value={p.portfolio_id}>{p.portfolio_name}</option>)}
              </select>
              <ChevronDown aria-hidden className="pointer-events-none absolute right-2.5 top-3 size-3.5 text-muted" />
            </label>
            <button
              type="button"
              onClick={onSearch}
              aria-label="Open command palette"
              className="flex items-center gap-2 rounded-lg border border-line bg-surface p-2.5 text-muted sm:min-w-40"
            >
              <Search className="size-4" />
              <span className="hidden text-xs sm:inline">Search anything</span>
              <kbd className="ml-auto hidden items-center gap-0.5 text-xs sm:flex"><Command className="size-3" />K</kbd>
            </button>
            <button
              type="button"
              className="profile-avatar"
              aria-label="Open personal profile"
              aria-current={view === 'profile' ? 'page' : undefined}
              title="Personal profile"
              onClick={() => onView('profile')}
            >
              <UserRound size={20} aria-hidden="true" />
            </button>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="app-content mx-auto min-w-0 max-w-screen-2xl space-y-7 p-4 sm:p-8 lg:p-10">{children}</main>
        <footer className="px-4 pb-6 text-xs text-muted sm:px-8 lg:px-10">FinSight <span className="mx-2 text-line-strong">·</span> Portfolio workspace</footer>
      </div>
    </div>
  );
}
