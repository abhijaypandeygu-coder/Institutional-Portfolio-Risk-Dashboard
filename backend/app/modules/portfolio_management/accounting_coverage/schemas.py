"""Pydantic v2 Schemas for M07-M08 Portfolio Accounting Data Coverage."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.portfolio_management.accounting_coverage.models import (
    AccountingDomain,
    RecordOrigin,
)


class AccountingStagingCreate(BaseModel):
    portfolio_id: str
    account_id: Optional[str] = None
    domain: AccountingDomain
    subtype: str = Field(..., min_length=2, max_length=64)
    record_origin: RecordOrigin = RecordOrigin.EXTERNAL_BROKER_RECORD
    source_provider: str = Field(..., min_length=2, max_length=64)
    external_reference_id: Optional[str] = None
    instrument_id: Optional[str] = None
    effective_date: date
    currency: str = Field(..., min_length=3, max_length=3)

    quantity: Optional[Decimal] = None
    gross_amount: Optional[Decimal] = None
    net_amount: Optional[Decimal] = None
    cost_basis: Optional[Decimal] = None
    market_value: Optional[Decimal] = None
    tax_withheld: Optional[Decimal] = None
    total_liabilities: Optional[Decimal] = None
    payload_metadata: Dict[str, Any] = Field(default_factory=dict)


class AccountingStagingResponse(AccountingStagingCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    staging_id: str
    validation_status: str
    reconciliation_status: str
    ingested_at: datetime


class AccountingReconcileRequest(BaseModel):
    portfolio_id: str
    domain: AccountingDomain
    effective_date: date
    currency: str = Field(..., min_length=3, max_length=3)
    external_value: Optional[Decimal] = None
    internal_ledger_value: Optional[Decimal] = None
    tolerance: Decimal = Decimal("0.01")


class AccountingReconcileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    diff_id: str
    portfolio_id: str
    domain: str
    effective_date: date
    currency: str
    external_value: Optional[Decimal] = None
    internal_ledger_value: Optional[Decimal] = None
    difference_amount: Optional[Decimal] = None
    status: str
    notes: Optional[str] = None
    created_at: datetime
