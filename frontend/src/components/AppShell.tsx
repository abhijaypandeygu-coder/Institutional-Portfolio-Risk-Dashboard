import React, { useEffect, useRef, useState } from 'react';
import {
  LayoutDashboard, ShieldAlert, ChartNoAxesCombined, FlaskConical, Cable,
  Search, Command, ChevronDown, ChevronRight, PanelLeft, UserRound, X, type LucideIcon,
} from 'lucide-react';

export type DashboardView =
  | 'overview' | 'alerts' | 'liquidity' | 'stress' | 'providers' | 'profile';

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
    ],
  },
  {
    id: 'data_analytics',
    label: 'DATA & ANALYTICS',
    items: [
      { id: 'providers', name: 'Data Feeds', icon: Cable },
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
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    workspace: true,
    data_analytics: true,
  });
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  useEffect(() => {
    window.scrollTo(0, 0);
    const activeGroup = NAV_GROUPS.find(g => g.items.some(item => item.id === view));
    if (activeGroup) {
      setOpenGroups(prev => (prev[activeGroup.id] ? prev : { ...prev, [activeGroup.id]: true }));
    }
  }, [view]);

  useEffect(() => {
    const closeMobile = (restoreFocus = false) => {
      if (mobileNav.current?.hasAttribute('open')) {
        mobileNav.current.removeAttribute('open');
        if (restoreFocus) {
          mobileNav.current.querySelector<HTMLElement>('summary')?.focus();
        }
      }
    };
    const handlePointerDown = (e: PointerEvent) => {
      if (mobileNav.current?.hasAttribute('open') && !mobileNav.current.contains(e.target as Node)) {
        closeMobile(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && mobileNav.current?.hasAttribute('open')) {
        e.preventDefault();
        closeMobile(true);
      }
    };
    document.addEventListener('pointerdown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  const toggleGroup = (id: string) => {
    setOpenGroups(prev => ({ ...prev, [id]: !prev[id] }));
  };

  const q = menuFilter.trim().toLowerCase();

  const renderGroupedNavigation = (close?: () => void) => {
    const matchingGroups = NAV_GROUPS.map(group => {
      const filteredItems = q
        ? group.items.filter(item => item.name.toLowerCase().includes(q) || group.label.toLowerCase().includes(q))
        : group.items;
      return { group, filteredItems };
    }).filter(({ filteredItems }) => !q || filteredItems.length > 0);

    return (
      <nav aria-label="Dashboard views" className="space-y-1.5">
        {matchingGroups.length === 0 ? (
          <p className="px-2.5 py-2 text-xs text-muted">
            No views match &ldquo;{menuFilter.trim()}&rdquo;.
          </p>
        ) : (
          matchingGroups.map(({ group, filteredItems }) => {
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
          })
        )}
      </nav>
    );
  };

  return (
    <div
      data-section={view}
      data-sidebar-collapsed={sidebarCollapsed ? 'true' : undefined}
      className="app-shell min-h-dvh bg-canvas text-ink"
    >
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
          <div className="flex flex-1 flex-col items-center gap-2 w-full">
            <button
              type="button"
              onClick={() => setSidebarCollapsed(false)}
              aria-label="Expand sidebar"
              className="rounded-lg p-2 text-muted hover:bg-canvas hover:text-ink transition-colors"
              title="Expand sidebar"
            >
              <PanelLeft className="size-4" />
            </button>
            <nav aria-label="Dashboard views" className="mt-2 flex flex-col items-center gap-1.5 w-full">
              {NAV_GROUPS.flatMap(g => g.items).map(v => (
                <button
                  type="button"
                  key={v.id}
                  data-section={v.id}
                  aria-label={v.name}
                  title={v.name}
                  aria-current={view === v.id ? 'page' : undefined}
                  onClick={() => onView(v.id)}
                  className={`workspace-link !w-10 !min-h-10 !p-0 justify-center ${
                    view === v.id ? 'bg-brand-soft text-brand font-semibold' : ''
                  }`}
                >
                  <span className="workspace-glyph"><v.icon aria-hidden="true" size={16} strokeWidth={2} /></span>
                </button>
              ))}
            </nav>
          </div>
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
              {menuFilter && (
                <button
                  type="button"
                  onClick={() => setMenuFilter('')}
                  aria-label="Clear menu filter"
                  className="rounded p-0.5 text-muted hover:text-ink shrink-0"
                >
                  <X className="size-3" />
                </button>
              )}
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
        <header className="app-toolbar flex flex-nowrap items-center justify-between gap-2 border-b border-line bg-canvas px-3 py-2.5 sm:gap-3 sm:px-8 sm:py-4">
          <div className="flex min-w-0 shrink-0 items-center gap-2 sm:gap-3">
            <details ref={mobileNav} className="relative lg:hidden">
              <summary aria-label="Open navigation" className="list-none rounded-lg border border-line bg-surface p-2 sm:p-2.5"><PanelLeft className="size-4" /></summary>
              <div className="absolute left-0 top-12 z-40 w-64 rounded-2xl border border-line bg-surface p-3 shadow-lg space-y-3">
                <div className="flex items-center gap-2 rounded-full border border-line bg-canvas px-3 py-1.5 focus-within:border-brand transition-colors">
                  <Search className="size-3.5 text-muted shrink-0" />
                  <input
                    type="text"
                    value={menuFilter}
                    onChange={e => setMenuFilter(e.target.value)}
                    aria-label="Filter mobile menu"
                    placeholder="Filter menu..."
                    className="min-w-0 flex-1 bg-transparent text-xs text-ink placeholder:text-muted focus:outline-none"
                  />
                  {menuFilter && (
                    <button
                      type="button"
                      onClick={() => setMenuFilter('')}
                      aria-label="Clear mobile menu filter"
                      className="rounded p-0.5 text-muted hover:text-ink shrink-0"
                    >
                      <X className="size-3" />
                    </button>
                  )}
                </div>
                {renderGroupedNavigation(() => {
                  mobileNav.current?.removeAttribute('open');
                  mobileNav.current?.querySelector<HTMLElement>('summary')?.focus();
                })}
                <div className="border-t border-line pt-3 space-y-2">
                  <button
                    type="button"
                    onClick={() => {
                      onView('profile');
                      mobileNav.current?.removeAttribute('open');
                    }}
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
                  <div className="rounded-xl border border-line bg-canvas/70 px-3 py-2">
                    <span className="flex items-center gap-2 text-xs font-semibold text-ink">
                      <span className="size-2 rounded-full bg-emerald-600" />
                      Local workspace
                    </span>
                  </div>
                </div>
              </div>
            </details>
            <div className="hidden items-center gap-2 text-sm sm:flex">
              <span className="text-muted">Workspace</span>
              <span className="text-line-strong">/</span>
              <span className="font-medium">{views.find(v => v.id === view)?.name}</span>
            </div>
            <span className="text-sm font-semibold sm:hidden">FinSight</span>
          </div>
          <div className="flex min-w-0 items-center gap-1.5 sm:gap-3">
            {portfolios.length > 1 ? (
              <label className="relative block min-w-0">
                <span className="sr-only">Select active portfolio</span>
                <select
                  value={portfolio}
                  onChange={e => onPortfolio(e.target.value)}
                  className="max-w-32 truncate appearance-none rounded-lg border border-line bg-surface py-2 pl-2.5 pr-7 text-xs font-medium text-secondary sm:max-w-56 sm:py-2.5 sm:pl-3 sm:pr-8"
                >
                  {portfolios.map(p => <option key={p.portfolio_id} value={p.portfolio_id}>{p.portfolio_name}</option>)}
                </select>
                <ChevronDown aria-hidden className="pointer-events-none absolute right-2 top-2.5 size-3.5 text-muted sm:right-2.5 sm:top-3" />
              </label>
            ) : portfolios.length === 1 ? (
              <span className="max-w-32 truncate rounded-lg border border-line bg-surface px-2.5 py-2 text-xs font-medium text-secondary sm:max-w-56 sm:px-3 sm:py-2.5">
                {portfolios[0].portfolio_name}
              </span>
            ) : null}
            <button
              type="button"
              onClick={onSearch}
              aria-label="Open command palette"
              className="flex shrink-0 items-center gap-2 rounded-lg border border-line bg-surface p-2 text-muted sm:min-w-40 sm:p-2.5"
            >
              <Search className="size-4" />
              <span className="hidden text-xs sm:inline">Search anything</span>
              <kbd className="ml-auto hidden items-center gap-0.5 text-xs sm:flex"><Command className="size-3" />K</kbd>
            </button>
            <button
              type="button"
              className="profile-avatar shrink-0"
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
