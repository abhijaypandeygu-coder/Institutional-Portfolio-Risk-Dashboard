"""M08 Authoritative Accounting Service: Trade/Settlement, Cash, FIFO Lots, NAV, Collateral & Derivatives."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.portfolio_management.accounting_ledger.models import (
    AccountingLot,
    AccountingPosition,
    AccountingTrade,
    CashAccountBalance,
    CollateralAndFundingRecord,
    DerivativeContractLedger,
    LedgerPostingEntry,
    NavSnapshotRecord,
    RealizedPnlRecord,
    SettlementRecord,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuthoritativeAccountingService:
    """Authoritative M08 accounting workflows using Decimal precision and idempotent postings."""

    @staticmethod
    async def _adjust_cash(
        db: AsyncSession, portfolio_id: str, currency: str, category: str, delta: Decimal
    ) -> CashAccountBalance:
        acct = (
            await db.execute(
                select(CashAccountBalance).where(
                    CashAccountBalance.portfolio_id == portfolio_id,
                    CashAccountBalance.currency == currency.upper(),
                    CashAccountBalance.cash_category == category.upper(),
                )
            )
        ).scalar_one_or_none()
        if acct is None:
            acct = CashAccountBalance(
                portfolio_id=portfolio_id,
                currency=currency.upper(),
                cash_category=category.upper(),
                balance=Decimal("0"),
            )
            db.add(acct)
        acct.balance = Decimal(acct.balance or "0") + delta
        acct.updated_at = utc_now()
        await db.flush()
        return acct

    @classmethod
    async def capture_trade(
        cls,
        db: AsyncSession,
        external_trade_id: str,
        portfolio_id: str,
        instrument_id: str,
        transaction_type: str,
        quantity: Decimal,
        execution_price: Decimal,
        trade_date: date,
        settlement_date: date,
        commission_and_fees: Decimal = Decimal("0"),
        trade_currency: str = "USD",
        instrument_type: str = "EQUITY",
    ) -> AccountingTrade:
        if quantity <= Decimal("0") or execution_price < Decimal("0"):
            raise ValueError("Trade quantity must be positive and execution_price non-negative.")

        dup = (
            await db.execute(
                select(AccountingTrade).where(AccountingTrade.external_trade_id == external_trade_id)
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise ValueError(f"Duplicate external_trade_id '{external_trade_id}' rejected.")

        tx = transaction_type.upper()
        gross = quantity * execution_price
        net = gross + commission_and_fees if tx == "BUY" else gross - commission_and_fees

        trade = AccountingTrade(
            external_trade_id=external_trade_id,
            portfolio_id=portfolio_id,
            instrument_id=instrument_id,
            transaction_type=tx,
            quantity=quantity,
            execution_price=execution_price,
            gross_consideration=gross,
            commission_and_fees=commission_and_fees,
            net_consideration=net,
            trade_currency=trade_currency.upper(),
            trade_date=trade_date,
            settlement_date=settlement_date,
            status="EXECUTED_UNSETTLED",
        )
        db.add(trade)
        await db.flush()
        await db.refresh(trade)

        # Update trade-date position & unsettled quantity (never mark settled at execution!)
        pos = (
            await db.execute(
                select(AccountingPosition).where(
                    AccountingPosition.portfolio_id == portfolio_id,
                    AccountingPosition.instrument_id == instrument_id,
                )
            )
        ).scalar_one_or_none()
        if pos is None:
            pos = AccountingPosition(
                portfolio_id=portfolio_id,
                instrument_id=instrument_id,
                instrument_type=instrument_type.upper(),
                local_currency=trade_currency.upper(),
                reporting_currency=trade_currency.upper(),
                trade_date_qty=Decimal("0"),
                settled_qty=Decimal("0"),
                unsettled_buy_qty=Decimal("0"),
                unsettled_sell_qty=Decimal("0"),
                reserved_qty=Decimal("0"),
                average_cost=Decimal("0"),
                carrying_value=Decimal("0"),
            )
            db.add(pos)

        if tx == "BUY":
            prev_cost = Decimal(pos.carrying_value or "0")
            pos.trade_date_qty = Decimal(pos.trade_date_qty or "0") + quantity
            pos.unsettled_buy_qty = Decimal(pos.unsettled_buy_qty or "0") + quantity
            pos.carrying_value = prev_cost + net
            if pos.trade_date_qty > Decimal("0"):
                pos.average_cost = pos.carrying_value / pos.trade_date_qty
            db.add(
                AccountingLot(
                    portfolio_id=portfolio_id,
                    instrument_id=instrument_id,
                    acquisition_trade_id=trade.trade_id,
                    open_qty=quantity,
                    remaining_qty=quantity,
                    unit_cost=net / quantity,
                    currency=trade_currency.upper(),
                )
            )
            await cls._adjust_cash(db, portfolio_id, trade_currency, "UNSETTLED", -net)
        elif tx == "SELL":
            pos.trade_date_qty = Decimal(pos.trade_date_qty) - quantity
            pos.unsettled_sell_qty = Decimal(pos.unsettled_sell_qty) + quantity
            await cls._adjust_cash(db, portfolio_id, trade_currency, "UNSETTLED", net)
            await cls.realize_pnl_fifo(
                db,
                portfolio_id=portfolio_id,
                instrument_id=instrument_id,
                disposal_trade_id=trade.trade_id,
                sell_qty=quantity,
                proceeds_total=gross,
                fees=commission_and_fees,
                currency=trade_currency,
            )

        db.add(
            SettlementRecord(
                trade_id=trade.trade_id,
                expected_qty=quantity,
                expected_cash=net,
                currency=trade_currency.upper(),
                status="PENDING",
            )
        )
        db.add(
            LedgerPostingEntry(
                idempotency_key=f"TRADE:{trade.trade_id}",
                portfolio_id=portfolio_id,
                event_type=f"TRADE_{tx}",
                debit_credit="DEBIT" if tx == "BUY" else "CREDIT",
                amount=net,
                currency=trade_currency.upper(),
                source_ref=trade.trade_id,
            )
        )
        await db.flush()
        await db.refresh(trade)
        return trade

    @classmethod
    async def confirm_settlement(
        cls, db: AsyncSession, trade_id: str, settled_qty: Decimal, settled_cash: Decimal
    ) -> SettlementRecord:
        trade = (
            await db.execute(select(AccountingTrade).where(AccountingTrade.trade_id == trade_id))
        ).scalar_one()
        stl = (
            await db.execute(select(SettlementRecord).where(SettlementRecord.trade_id == trade_id))
        ).scalar_one()
        pos = (
            await db.execute(
                select(AccountingPosition).where(
                    AccountingPosition.portfolio_id == trade.portfolio_id,
                    AccountingPosition.instrument_id == trade.instrument_id,
                )
            )
        ).scalar_one()

        stl.settled_qty = Decimal(stl.settled_qty) + settled_qty
        stl.settled_cash = Decimal(stl.settled_cash) + settled_cash
        full = stl.settled_qty >= stl.expected_qty
        stl.status = "SETTLED" if full else "PARTIALLY_SETTLED"
        stl.settled_at = utc_now()
        trade.status = "SETTLED" if full else "PARTIALLY_SETTLED"

        if trade.transaction_type == "BUY":
            pos.settled_qty = Decimal(pos.settled_qty) + settled_qty
            pos.unsettled_buy_qty = max(Decimal("0"), Decimal(pos.unsettled_buy_qty) - settled_qty)
            await cls._adjust_cash(db, trade.portfolio_id, trade.trade_currency, "UNSETTLED", settled_cash)
            await cls._adjust_cash(db, trade.portfolio_id, trade.trade_currency, "AVAILABLE", -settled_cash)
        elif trade.transaction_type == "SELL":
            pos.settled_qty = Decimal(pos.settled_qty) - settled_qty
            pos.unsettled_sell_qty = max(Decimal("0"), Decimal(pos.unsettled_sell_qty) - settled_qty)
            await cls._adjust_cash(db, trade.portfolio_id, trade.trade_currency, "UNSETTLED", -settled_cash)
            await cls._adjust_cash(db, trade.portfolio_id, trade.trade_currency, "AVAILABLE", settled_cash)

        await db.flush()
        await db.refresh(stl)
        return stl

    @staticmethod
    async def reverse_trade(
        db: AsyncSession, trade_id: str, reason: str
    ) -> AccountingTrade:
        orig = (
            await db.execute(select(AccountingTrade).where(AccountingTrade.trade_id == trade_id))
        ).scalar_one()
        if orig.status == "REVERSED":
            raise ValueError("Trade is already reversed.")
        orig.status = "REVERSED"

        rev = AccountingTrade(
            external_trade_id=f"REV-{orig.external_trade_id}",
            portfolio_id=orig.portfolio_id,
            instrument_id=orig.instrument_id,
            transaction_type="REVERSAL",
            quantity=orig.quantity,
            execution_price=orig.execution_price,
            gross_consideration=orig.gross_consideration,
            commission_and_fees=orig.commission_and_fees,
            net_consideration=orig.net_consideration,
            trade_currency=orig.trade_currency,
            trade_date=orig.trade_date,
            settlement_date=orig.settlement_date,
            status="REVERSED",
            original_trade_id=orig.trade_id,
            correction_reason=reason,
        )
        db.add(rev)
        db.add(
            LedgerPostingEntry(
                idempotency_key=f"REV:{orig.trade_id}",
                portfolio_id=orig.portfolio_id,
                event_type="TRADE_REVERSAL",
                debit_credit="CREDIT",
                amount=orig.net_consideration,
                currency=orig.trade_currency,
                source_ref=orig.trade_id,
            )
        )
        await db.flush()
        await db.refresh(rev)
        return rev

    @staticmethod
    async def realize_pnl_fifo(
        db: AsyncSession,
        portfolio_id: str,
        instrument_id: str,
        disposal_trade_id: str,
        sell_qty: Decimal,
        proceeds_total: Decimal,
        fees: Decimal,
        currency: str,
    ) -> Decimal:
        lots = (
            await db.execute(
                select(AccountingLot)
                .where(
                    AccountingLot.portfolio_id == portfolio_id,
                    AccountingLot.instrument_id == instrument_id,
                    AccountingLot.remaining_qty > Decimal("0"),
                )
                .order_by(AccountingLot.id.asc())
            )
        ).scalars().all()

        qty_left = sell_qty
        total_pnl = Decimal("0")
        unit_proceeds = proceeds_total / sell_qty
        for lot in lots:
            if qty_left <= Decimal("0"):
                break
            take = min(Decimal(lot.remaining_qty), qty_left)
            lot.remaining_qty = Decimal(lot.remaining_qty) - take
            cost_basis = take * Decimal(lot.unit_cost)
            gross_proc = take * unit_proceeds
            alloc_fee = fees * (take / sell_qty)
            pnl = gross_proc - cost_basis - alloc_fee
            total_pnl += pnl
            qty_left -= take
            db.add(
                RealizedPnlRecord(
                    portfolio_id=portfolio_id,
                    instrument_id=instrument_id,
                    disposal_trade_id=disposal_trade_id,
                    lot_id=lot.lot_id,
                    closed_qty=take,
                    cost_basis=cost_basis,
                    proceeds=gross_proc,
                    fees=alloc_fee,
                    realized_pnl=pnl,
                    cost_basis_method="FIFO",
                    currency=currency.upper(),
                )
            )
        await db.flush()
        return total_pnl

    @staticmethod
    async def calculate_nav_snapshot(
        db: AsyncSession,
        portfolio_id: str,
        valuation_date: date,
        total_assets: Decimal,
        total_liabilities: Decimal,
        accrued_fees: Decimal = Decimal("0"),
        reporting_currency: str = "USD",
        units_outstanding: Optional[Decimal] = None,
    ) -> NavSnapshotRecord:
        nav = total_assets - total_liabilities - accrued_fees
        nav_per_unit = (nav / units_outstanding) if (units_outstanding and units_outstanding > Decimal("0")) else None
        rec = NavSnapshotRecord(
            portfolio_id=portfolio_id,
            valuation_date=valuation_date,
            reporting_currency=reporting_currency.upper(),
            total_assets=total_assets,
            total_liabilities=total_liabilities,
            accrued_fees=accrued_fees,
            nav=nav,
            units_outstanding=units_outstanding,
            nav_per_unit=nav_per_unit,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def record_collateral(
        db: AsyncSession,
        portfolio_id: str,
        record_kind: str,
        counterparty: str,
        currency: str,
        market_value: Decimal,
        haircut_pct: Decimal,
        encumbered: bool = True,
    ) -> CollateralAndFundingRecord:
        adjusted = market_value * (Decimal("1") - haircut_pct / Decimal("100"))
        rec = CollateralAndFundingRecord(
            portfolio_id=portfolio_id,
            record_kind=record_kind.upper(),
            counterparty=counterparty,
            currency=currency.upper(),
            market_value=market_value,
            haircut_pct=haircut_pct,
            adjusted_value=adjusted,
            encumbered=encumbered,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def register_derivative_contract(
        db: AsyncSession,
        portfolio_id: str,
        instrument_type: str,
        underlying_id: str,
        counterparty: str,
        currency: str,
        notional_amount: Decimal,
        market_value: Decimal,
        expiry_date: date,
        multiplier: Decimal = Decimal("1"),
    ) -> DerivativeContractLedger:
        rec = DerivativeContractLedger(
            portfolio_id=portfolio_id,
            instrument_type=instrument_type.upper(),
            underlying_id=underlying_id,
            counterparty=counterparty,
            currency=currency.upper(),
            notional_amount=notional_amount,
            market_value=market_value,
            multiplier=multiplier,
            expiry_date=expiry_date,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec
