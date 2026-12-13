"""Service layer for M03.05-M03.08 Position, Cash, Trade, NAV & CA Reconciliation."""
from decimal import Decimal
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.market_data_quality.reconciliation.models import (
    ReconciliationRunRecord,
)
from backend.app.modules.market_data_quality.reconciliation.schemas import (
    CashReconcileRequest,
    CorporateActionValidateRequest,
    NavReconcileRequest,
    PositionReconcileRequest,
    TradeReconcileRequest,
)


class ReconciliationService:
    """Identifies reconciliation breaks without mutating authoritative M08/M05 records."""

    @staticmethod
    async def reconcile_positions(
        db: AsyncSession, req: PositionReconcileRequest
    ) -> ReconciliationRunRecord:
        int_map = {p.instrument_id: p for p in req.internal_positions}
        ext_map = {p.instrument_id: p for p in req.external_positions}
        all_ids = sorted(set(int_map.keys()) | set(ext_map.keys()))

        breaks: List[Dict[str, Any]] = []
        matched = 0

        for iid in all_ids:
            ip = int_map.get(iid)
            ep = ext_map.get(iid)
            if ip is None and ep is not None:
                breaks.append({
                    "instrument_id": iid,
                    "status": "MISSING_INTERNAL",
                    "external_qty": str(ep.quantity),
                })
            elif ep is None and ip is not None:
                breaks.append({
                    "instrument_id": iid,
                    "status": "MISSING_EXTERNAL",
                    "internal_qty": str(ip.quantity),
                })
            elif ip is not None and ep is not None:
                if ip.currency.upper() != ep.currency.upper():
                    breaks.append({
                        "instrument_id": iid,
                        "status": "CURRENCY_MISMATCH",
                        "internal_currency": ip.currency.upper(),
                        "external_currency": ep.currency.upper(),
                    })
                elif (ip.quantity > 0 and ep.quantity < 0) or (ip.quantity < 0 and ep.quantity > 0):
                    breaks.append({
                        "instrument_id": iid,
                        "status": "SIGN_MISMATCH",
                        "internal_qty": str(ip.quantity),
                        "external_qty": str(ep.quantity),
                    })
                else:
                    diff = ip.quantity - ep.quantity
                    if abs(diff) <= req.tolerance_qty:
                        matched += 1
                    else:
                        breaks.append({
                            "instrument_id": iid,
                            "status": "BREAK_DETECTED",
                            "internal_qty": str(ip.quantity),
                            "external_qty": str(ep.quantity),
                            "difference": str(diff),
                        })

        rec = ReconciliationRunRecord(
            reconciliation_type="POSITION",
            portfolio_id=req.portfolio_id,
            external_source=req.external_source.upper(),
            effective_date=req.effective_date,
            overall_status="MATCHED" if not breaks else "BREAKS_DETECTED",
            total_items=len(all_ids),
            matched_count=matched,
            break_count=len(breaks),
            breaks_detail=breaks,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def reconcile_cash(
        db: AsyncSession, req: CashReconcileRequest
    ) -> ReconciliationRunRecord:
        expected_closing = req.opening_balance + req.inflows - req.outflows + req.adjustments
        bridge_diff = req.internal_closing_balance - expected_closing
        ext_diff = req.internal_closing_balance - req.external_closing_balance

        breaks: List[Dict[str, Any]] = []
        if abs(bridge_diff) > req.tolerance_amount:
            breaks.append({
                "account_id": req.account_id,
                "status": "INTERNAL_BRIDGE_BREAK",
                "expected_closing": str(expected_closing),
                "internal_closing": str(req.internal_closing_balance),
                "difference": str(bridge_diff),
            })
        if abs(ext_diff) > req.tolerance_amount:
            breaks.append({
                "account_id": req.account_id,
                "status": "EXTERNAL_BALANCE_BREAK",
                "internal_closing": str(req.internal_closing_balance),
                "external_closing": str(req.external_closing_balance),
                "difference": str(ext_diff),
            })

        rec = ReconciliationRunRecord(
            reconciliation_type="CASH",
            portfolio_id=req.portfolio_id,
            external_source=req.external_source.upper(),
            effective_date=req.effective_date,
            overall_status="MATCHED" if not breaks else "BREAKS_DETECTED",
            total_items=1,
            matched_count=1 if not breaks else 0,
            break_count=len(breaks),
            breaks_detail=breaks,
            summary_json={
                "currency": req.currency.upper(),
                "expected_closing_bridge": str(expected_closing),
                "external_difference": str(ext_diff),
            },
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def reconcile_trades(
        db: AsyncSession, req: TradeReconcileRequest
    ) -> ReconciliationRunRecord:
        # Reject unconfirmed order events
        for t in req.internal_trades + req.external_trades:
            if not t.is_executed_trade:
                raise ValueError(f"Record {t.trade_id} is not an executed trade; cannot reconcile unconfirmed orders.")

        int_map = {t.trade_id: t for t in req.internal_trades}
        ext_map = {t.trade_id: t for t in req.external_trades}
        all_ids = sorted(set(int_map.keys()) | set(ext_map.keys()))

        breaks: List[Dict[str, Any]] = []
        matched = 0
        for tid in all_ids:
            it = int_map.get(tid)
            et = ext_map.get(tid)
            if it is None:
                breaks.append({"trade_id": tid, "status": "MISSING_INTERNAL"})
            elif et is None:
                breaks.append({"trade_id": tid, "status": "MISSING_EXTERNAL"})
            elif it.side.upper() != et.side.upper() or it.quantity != et.quantity:
                breaks.append({
                    "trade_id": tid,
                    "status": "TERM_MISMATCH",
                    "internal": {"side": it.side, "qty": str(it.quantity)},
                    "external": {"side": et.side, "qty": str(et.quantity)},
                })
            elif abs(it.price - et.price) > req.price_tolerance:
                breaks.append({
                    "trade_id": tid,
                    "status": "PRICE_MISMATCH",
                    "internal_price": str(it.price),
                    "external_price": str(et.price),
                })
            else:
                matched += 1

        rec = ReconciliationRunRecord(
            reconciliation_type="TRADE",
            portfolio_id=req.portfolio_id,
            external_source=req.external_source.upper(),
            effective_date=req.effective_date,
            overall_status="MATCHED" if not breaks else "BREAKS_DETECTED",
            total_items=len(all_ids),
            matched_count=matched,
            break_count=len(breaks),
            breaks_detail=breaks,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def reconcile_nav(
        db: AsyncSession, req: NavReconcileRequest
    ) -> ReconciliationRunRecord:
        diff = req.internal_nav - req.external_nav
        breaks: List[Dict[str, Any]] = []
        component_diffs: Dict[str, str] = {}

        if abs(diff) > req.tolerance_amount:
            if req.external_components:
                ic, ec = req.internal_components, req.external_components
                component_diffs = {
                    "gross_assets_diff": str(ic.gross_assets - ec.gross_assets),
                    "liabilities_diff": str(ic.liabilities - ec.liabilities),
                    "cash_diff": str(ic.cash - ec.cash),
                    "fees_diff": str(ic.fees_and_expenses - ec.fees_and_expenses),
                    "fx_translation_diff": str(ic.fx_translation - ec.fx_translation),
                }
            breaks.append({
                "status": "NAV_BREAK",
                "internal_nav": str(req.internal_nav),
                "external_nav": str(req.external_nav),
                "difference": str(diff),
                "component_diffs": component_diffs,
            })

        rec = ReconciliationRunRecord(
            reconciliation_type="NAV",
            portfolio_id=req.portfolio_id,
            external_source=req.external_source.upper(),
            effective_date=req.effective_date,
            overall_status="MATCHED" if not breaks else "BREAKS_DETECTED",
            total_items=1,
            matched_count=1 if not breaks else 0,
            break_count=len(breaks),
            breaks_detail=breaks,
            summary_json={"currency": req.currency.upper(), "nav_difference": str(diff)},
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def validate_corporate_action_sources(
        db: AsyncSession, req: CorporateActionValidateRequest
    ) -> ReconciliationRunRecord:
        breaks: List[Dict[str, Any]] = []
        terms = req.source_terms
        if len(terms) >= 2:
            ex_dates = {t.ex_date for t in terms}
            ratios = {t.ratio_or_amount for t in terms}
            cancelled_flags = {t.is_cancelled for t in terms}
            if len(ex_dates) > 1:
                breaks.append({"conflict": "EX_DATE_CONFLICT", "values": [str(d) for d in sorted(ex_dates)]})
            if len(ratios) > 1:
                breaks.append({"conflict": "RATIO_OR_AMOUNT_CONFLICT", "values": [str(r) for r in sorted(ratios)]})
            if len(cancelled_flags) > 1:
                breaks.append({"conflict": "CANCELLATION_STATUS_CONFLICT"})

        rec = ReconciliationRunRecord(
            reconciliation_type="CORPORATE_ACTION",
            portfolio_id=req.instrument_id,
            external_source=",".join(t.source_provider.upper() for t in terms),
            effective_date=req.effective_date,
            overall_status="MATCHED" if not breaks else "BREAKS_DETECTED",
            total_items=len(terms),
            matched_count=len(terms) if not breaks else 0,
            break_count=len(breaks),
            breaks_detail=breaks,
            summary_json={"event_id": req.event_id},
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_breaks(db: AsyncSession) -> List[ReconciliationRunRecord]:
        res = await db.execute(
            select(ReconciliationRunRecord)
            .where(ReconciliationRunRecord.break_count > 0)
            .order_by(ReconciliationRunRecord.created_at.desc())
        )
        return list(res.scalars().all())
