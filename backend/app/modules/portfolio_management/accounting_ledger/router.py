"""M08 Authoritative Accounting Ledger API Router."""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.portfolio_management.accounting_ledger.models import (
    AccountingPosition,
    AccountingTrade,
    CashAccountBalance,
    CollateralAndFundingRecord,
    DerivativeContractLedger,
    NavSnapshotRecord,
    RealizedPnlRecord,
)

router = APIRouter(prefix="/api/v1/accounting", tags=["M08 Authoritative Accounting Ledger"])


@router.get("/overview/{portfolio_id}")
async def get_accounting_overview(
    portfolio_id: str, db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    positions_count = (
        await db.execute(
            select(func.count(AccountingPosition.id)).where(
                AccountingPosition.portfolio_id == portfolio_id
            )
        )
    ).scalar_one()
    trades_count = (
        await db.execute(
            select(func.count(AccountingTrade.id)).where(
                AccountingTrade.portfolio_id == portfolio_id
            )
        )
    ).scalar_one()
    realized_pnl = (
        await db.execute(
            select(func.coalesce(func.sum(RealizedPnlRecord.realized_pnl), 0)).where(
                RealizedPnlRecord.portfolio_id == portfolio_id
            )
        )
    ).scalar_one()
    latest_nav = (
        await db.execute(
            select(NavSnapshotRecord)
            .where(NavSnapshotRecord.portfolio_id == portfolio_id)
            .order_by(NavSnapshotRecord.id.desc())
        )
    ).scalars().first()
    derivatives_count = (
        await db.execute(
            select(func.count(DerivativeContractLedger.id)).where(
                DerivativeContractLedger.portfolio_id == portfolio_id
            )
        )
    ).scalar_one()

    return {
        "portfolio_id": portfolio_id,
        "positions_count": positions_count,
        "trades_count": trades_count,
        "total_realized_pnl": float(realized_pnl or 0),
        "latest_nav": float(latest_nav.nav) if latest_nav else None,
        "derivatives_count": derivatives_count,
    }


@router.get("/positions/{portfolio_id}")
async def list_positions(
    portfolio_id: str, db: AsyncSession = Depends(get_db)
) -> List[Dict[str, Any]]:
    rows = (
        await db.execute(
            select(AccountingPosition).where(AccountingPosition.portfolio_id == portfolio_id)
        )
    ).scalars().all()
    return [
        {
            "position_id": r.position_id,
            "instrument_id": r.instrument_id,
            "instrument_type": r.instrument_type,
            "local_currency": r.local_currency,
            "trade_date_qty": float(r.trade_date_qty),
            "settled_qty": float(r.settled_qty),
            "unsettled_buy_qty": float(r.unsettled_buy_qty),
            "unsettled_sell_qty": float(r.unsettled_sell_qty),
            "carrying_value": float(r.carrying_value),
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/trades/{portfolio_id}")
async def list_trades(
    portfolio_id: str, db: AsyncSession = Depends(get_db)
) -> List[Dict[str, Any]]:
    rows = (
        await db.execute(
            select(AccountingTrade).where(AccountingTrade.portfolio_id == portfolio_id)
        )
    ).scalars().all()
    return [
        {
            "trade_id": r.trade_id,
            "external_trade_id": r.external_trade_id,
            "instrument_id": r.instrument_id,
            "transaction_type": r.transaction_type,
            "quantity": float(r.quantity),
            "execution_price": float(r.execution_price),
            "net_consideration": float(r.net_consideration),
            "trade_currency": r.trade_currency,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/cash/{portfolio_id}")
async def list_cash_balances(
    portfolio_id: str, db: AsyncSession = Depends(get_db)
) -> List[Dict[str, Any]]:
    rows = (
        await db.execute(
            select(CashAccountBalance).where(CashAccountBalance.portfolio_id == portfolio_id)
        )
    ).scalars().all()
    return [
        {
            "cash_account_id": r.cash_account_id,
            "currency": r.currency,
            "cash_category": r.cash_category,
            "balance": float(r.balance),
        }
        for r in rows
    ]


@router.get("/derivatives/{portfolio_id}")
async def list_derivative_contracts(
    portfolio_id: str, db: AsyncSession = Depends(get_db)
) -> List[Dict[str, Any]]:
    rows = (
        await db.execute(
            select(DerivativeContractLedger).where(
                DerivativeContractLedger.portfolio_id == portfolio_id
            )
        )
    ).scalars().all()
    return [
        {
            "contract_id": r.contract_id,
            "instrument_type": r.instrument_type,
            "underlying_id": r.underlying_id,
            "counterparty": r.counterparty,
            "currency": r.currency,
            "notional_amount": float(r.notional_amount),
            "market_value": float(r.market_value),
            "confirmation_status": r.confirmation_status,
        }
        for r in rows
    ]
