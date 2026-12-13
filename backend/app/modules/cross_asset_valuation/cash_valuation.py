"""Cash & Cash-Equivalent Valuation Helper (M09)."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.market_reference_data.schemas import CurrencyConversionRequest
from backend.app.modules.market_reference_data.service import MarketReferenceDataService


async def value_cash_balance(
    db: AsyncSession,
    balance_local: Decimal,
    accrued_interest_local: Decimal,
    local_currency: str,
    base_currency: str,
    is_cash_equivalent: bool = False,
    is_restricted: bool = False,
    as_of: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Value bank cash or cash-equivalent instrument in native and base currency
    using M06 explicit FX conversion (V_base = V_local * FX_{local->base}).
    """
    total_local = balance_local + accrued_interest_local
    conv = await MarketReferenceDataService.convert_currency(
        db,
        CurrencyConversionRequest(
            amount=total_local,
            from_currency=local_currency,
            to_currency=base_currency,
            as_of=as_of,
        ),
    )
    if conv.status != "CONVERTED" or conv.converted_amount is None:
        return {
            "classification": "CASH_EQUIVALENT" if is_cash_equivalent else "BANK_CASH",
            "is_restricted": is_restricted,
            "local_currency": local_currency.upper(),
            "base_currency": base_currency.upper(),
            "local_value": total_local,
            "base_value": None,
            "fx_rate_used": None,
            "status": "UNAVAILABLE" if conv.status == "MISSING_FX_RATE" else "STALE",
            "reason": conv.reason,
        }

    return {
        "classification": "CASH_EQUIVALENT" if is_cash_equivalent else "BANK_CASH",
        "is_restricted": is_restricted,
        "local_currency": local_currency.upper(),
        "base_currency": base_currency.upper(),
        "local_value": total_local.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        "base_value": conv.converted_amount,
        "fx_rate_used": conv.fx_rate_used,
        "used_inverse_pair": conv.used_inverse_pair,
        "fx_observation_timestamp": conv.observation_timestamp,
        "status": "CALCULATED",
    }
