export type DQTabId =
  | 'exceptions'
  | 'reconciliation'
  | 'conflicts'
  | 'overrides'
  | 'rules'
  | 'freshness';

export interface DQFilters {
  portfolioId: string;
  assetClass: string;
  geography: string;
  provider: string;
  dataset: string;
  severity: string;
  validationStatus: string;
  dateRange: '1D' | '7D' | '30D' | '90D';
}

export interface DQRule {
  rule_id: string;
  rule_code: string;
  rule_name: string;
  rule_category: string;
  dataset_name: string;
  severity: string;
  current_version: number;
  enabled: boolean;
  rule_owner: string;
  threshold_value?: string | number | null;
  last_execution?: string;
  last_result?: 'PASS' | 'FAIL' | 'WARNING';
  created_at: string;
}

export interface ReconciliationBreakItem {
  id: string;
  reconciliation_type: 'POSITION' | 'CASH' | 'TRADE' | 'NAV' | 'CORPORATE_ACTION';
  mismatch_kind: 'QUANTITY_MISMATCH' | 'PRICE_MISMATCH' | 'UNMATCHED_TRANSACTION' | 'NAV_VARIANCE' | 'ENTITLEMENT_DIFF';
  portfolio_id: string;
  instrument_id: string;
  source_a_name: string;
  source_a_value: string;
  source_b_name: string;
  source_b_value: string;
  difference: string;
  tolerance: string;
  within_tolerance: boolean;
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  detected_at: string;
  resolution_status: 'OPEN' | 'INVESTIGATING' | 'ASSIGNED' | 'RESOLVED' | 'ESCALATED';
  assignee?: string;
}

export interface SourceConflictItem {
  conflict_id: string;
  conflict_type: 'PRICE' | 'POSITION' | 'REFERENCE' | 'TIMESTAMP';
  dataset_name: string;
  field_name: string;
  instrument_id?: string;
  provider_a: string;
  value_a: string;
  reliability_a: number;
  provider_b: string;
  value_b: string;
  reliability_b: number;
  selected_provider: string;
  selection_reason: string;
  status: 'OPEN' | 'RESOLVED';
  detected_at: string;
}

export interface DataOverrideItem {
  override_id: string;
  override_type: string;
  dataset_name: string;
  record_identifier: string;
  field_name: string;
  original_value: string;
  proposed_value: string;
  reason: string;
  requested_by: string;
  approved_by?: string | null;
  status: string;
  effective_date: string;
  expiry_date?: string | null;
  created_at: string;
}

export interface ExceptionItem {
  exception_id: string;
  title: string;
  dataset_name: string;
  portfolio_id?: string;
  provider_code?: string;
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  status: 'UNASSIGNED' | 'PENDING' | 'RESOLVED' | 'ESCALATED';
  assignee?: string;
  detected_at: string;
  resolution_note?: string;
}

export interface FreshnessFeedItem {
  coverage_id: string;
  asset_class: string;
  geography: string;
  dataset_name: string;
  provider_code: string;
  coverage_status: string;
  quality_status: string;
  expected_frequency: string;
  actual_frequency: string;
  delay_seconds: number;
  last_ingested_at: string;
  last_validated_at: string;
  missing_updates: number;
  provider_available: boolean;
  failure_count_7d: number;
}

export interface DimensionWeight {
  key: 'accuracy' | 'completeness' | 'timeliness' | 'consistency' | 'validity' | 'uniqueness';
  label: string;
  weightPct: number;
  description: string;
}

export const DOCUMENTED_DQ_METHODOLOGY: readonly DimensionWeight[] = [
  { key: 'accuracy', label: 'Data Accuracy', weightPct: 25, description: 'Agreement against authoritative sources & reconciliation tolerance checks.' },
  { key: 'completeness', label: 'Data Completeness', weightPct: 20, description: 'Presence of required fields, non-null prices, and zero missing updates.' },
  { key: 'timeliness', label: 'Data Timeliness', weightPct: 15, description: 'Feed freshness within expected update frequency & latency SLA.' },
  { key: 'consistency', label: 'Data Consistency', weightPct: 15, description: 'Cross-provider and cross-module agreement with zero unresolved conflicts.' },
  { key: 'validity', label: 'Data Validity', weightPct: 15, description: 'Pass rate across active schema, range, and domain DQ validation rules.' },
  { key: 'uniqueness', label: 'Data Uniqueness', weightPct: 10, description: 'Absence of duplicate observations, ticks, or transaction records.' },
] as const;
