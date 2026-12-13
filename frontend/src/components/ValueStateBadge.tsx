import React from 'react';
import {
  CheckCircle2,
  Calculator,
  Sparkles,
  Clock,
  AlertTriangle,
  HelpCircle,
  Ban,
  ShieldAlert,
  Loader2,
  MinusCircle,
  Lock,
} from 'lucide-react';

export type ValueState =
  | 'OBSERVED'
  | 'CALCULATED'
  | 'ESTIMATED'
  | 'DELAYED'
  | 'STALE'
  | 'MISSING'
  | 'UNAVAILABLE'
  | 'INVALID'
  | 'PENDING'
  | 'NOT_APPLICABLE'
  | 'SUPPRESSED';

export type ValidationBadgeState =
  | 'VALIDATED'
  | 'VALIDATED_WITH_WARNINGS'
  | 'NOT_VALIDATED'
  | 'VALIDATION_FAILED'
  | 'PENDING_VALIDATION'
  | 'EXPIRED_CERTIFICATION'
  | 'STALE_INPUT'
  | 'UNAVAILABLE'
  | 'NOT_APPLICABLE';

const STATE_CONFIG: Record<ValueState, { label: string; tone: string; Icon: React.FC<{ className?: string }> }> = {
  OBSERVED: { label: 'Observed', tone: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30', Icon: CheckCircle2 },
  CALCULATED: { label: 'Calculated', tone: 'bg-sky-500/15 text-sky-300 border-sky-500/30', Icon: Calculator },
  ESTIMATED: { label: 'Estimated', tone: 'bg-violet-500/15 text-violet-300 border-violet-500/30', Icon: Sparkles },
  DELAYED: { label: 'Delayed', tone: 'bg-amber-500/15 text-amber-300 border-amber-500/30', Icon: Clock },
  STALE: { label: 'Stale', tone: 'bg-orange-500/15 text-orange-300 border-orange-500/30', Icon: AlertTriangle },
  MISSING: { label: 'Missing', tone: 'bg-rose-500/15 text-rose-300 border-rose-500/30', Icon: HelpCircle },
  UNAVAILABLE: { label: 'Unavailable', tone: 'bg-slate-700/60 text-slate-300 border-slate-600', Icon: Ban },
  INVALID: { label: 'Invalid', tone: 'bg-rose-600/20 text-rose-200 border-rose-500/50', Icon: ShieldAlert },
  PENDING: { label: 'Pending', tone: 'bg-sky-500/10 text-sky-200 border-sky-500/20', Icon: Loader2 },
  NOT_APPLICABLE: { label: 'N/A', tone: 'bg-slate-800 text-slate-400 border-slate-700', Icon: MinusCircle },
  SUPPRESSED: { label: 'Suppressed', tone: 'bg-slate-800 text-slate-300 border-slate-600', Icon: Lock },
};

export const ValueStateBadge: React.FC<{ state: ValueState; reason?: string | null }> = ({ state, reason }) => {
  const cfg = STATE_CONFIG[state] ?? STATE_CONFIG.UNAVAILABLE;
  const Icon = cfg.Icon;
  return (
    <span
      role="status"
      aria-label={`Value state: ${cfg.label}${reason ? ` - ${reason}` : ''}`}
      title={reason ?? cfg.label}
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${cfg.tone}`}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
};

export const ValidationStatusBadge: React.FC<{ status: ValidationBadgeState; warnings?: number }> = ({
  status,
  warnings = 0,
}) => {
  const isOk = status === 'VALIDATED';
  const isWarn = status === 'VALIDATED_WITH_WARNINGS' || status === 'PENDING_VALIDATION' || status === 'STALE_INPUT';
  const tone = isOk
    ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
    : isWarn
    ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
    : 'bg-rose-500/15 text-rose-300 border-rose-500/30';

  const label = status.replace(/_/g, ' ');
  return (
    <span
      role="status"
      aria-label={`Validation status: ${label}${warnings > 0 ? `, ${warnings} warnings` : ''}`}
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${tone}`}
    >
      {isOk ? (
        <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />
      ) : (
        <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
      )}
      <span>
        {label}
        {warnings > 0 ? ` (${warnings})` : ''}
      </span>
    </span>
  );
};

/**
 * Formats financial values strictly: Missing/Unavailable/Pending/Suppressed never silently render as 0.
 */
export function formatFinancialValue(
  value: number | null | undefined,
  state: ValueState,
  currency?: string | null
): string {
  if (state === 'MISSING') return 'Missing';
  if (state === 'UNAVAILABLE') return 'Unavailable';
  if (state === 'PENDING') return 'Pending';
  if (state === 'SUPPRESSED') return 'Suppressed';
  if (state === 'NOT_APPLICABLE') return 'N/A';
  if (value === null || value === undefined || Number.isNaN(value)) return 'Missing';

  const formatted = Math.abs(value).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  const sign = value < 0 ? '-' : '';
  return currency ? `${sign}${currency} ${formatted}` : `${sign}${formatted}`;
}
