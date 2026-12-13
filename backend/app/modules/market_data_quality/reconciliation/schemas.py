"""Pydantic v2 Schemas for M03.05-M03.08 Reconciliation."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class PositionItem(BaseModel):
    instrument_id: str
    currency: str = Field(..., min_length=3, max_length=3)
    quantity: Decimal


class PositionReconcileRequest(BaseModel):
    portfolio_id: str
    external_source: str
    effective_date: date
    tolerance_qty: Decimal = Field(default=Decimal("0.0001"), ge=Decimal("0"))
    internal_positions: List[PositionItem]
    external_positions: List[PositionItem]


class CashReconcileRequest(BaseModel):
    portfolio_id: str
    account_id: str
    external_source: str
    effective_date: date
    currency: str = Field(..., min_length=3, max_length=3)
    opening_balance: Decimal
    inflows: Decimal
    outflows: Decimal
    adjustments: Decimal = Decimal("0")
    internal_closing_balance: Decimal
    external_closing_balance: Decimal
    tolerance_amount: Decimal = Field(default=Decimal("0.01"), ge=Decimal("0"))


class TradeItem(BaseModel):
    trade_id: str
    instrument_id: str
    side: str
    quantity: Decimal
    price: Decimal
    currency: str
    is_executed_trade: bool = True


class TradeReconcileRequest(BaseModel):
    portfolio_id: str
    external_source: str
    effective_date: date
    price_tolerance: Decimal = Field(default=Decimal("0.01"), ge=Decimal("0"))
    internal_trades: List[TradeItem]
    external_trades: List[TradeItem]


class NavComponentBridge(BaseModel):
    gross_assets: Decimal
    liabilities: Decimal
    cash: Decimal
    fees_and_expenses: Decimal
    fx_translation: Decimal = Decimal("0")


class NavReconcileRequest(BaseModel):
    portfolio_id: str
    external_source: str
    effective_date: date
    currency: str = Field(..., min_length=3, max_length=3)
    internal_nav: Decimal
    external_nav: Decimal
    internal_components: NavComponentBridge
    external_components: Optional[NavComponentBridge] = None
    tolerance_amount: Decimal = Field(default=Decimal("1.00"), ge=Decimal("0"))


class CorporateActionSourceTerm(BaseModel):
    source_provider: str
    event_type: str
    ex_date: date
    ratio_or_amount: Decimal
    currency: Optional[str] = None
    is_cancelled: bool = False


class CorporateActionValidateRequest(BaseModel):
    event_id: str
    instrument_id: str
    effective_date: date
    source_terms: List[CorporateActionSourceTerm]


class ReconciliationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    run_id: str
    reconciliation_type: str
    portfolio_id: str
    external_source: str
    effective_date: date
    overall_status: str
    total_items: int
    matched_count: int
    break_count: int
    breaks_detail: List[Dict[str, Any]]
    summary_json: Dict[str, Any]
    created_at: datetime
