"""Deterministic synthetic portfolio and position factories for unit tests."""
from decimal import Decimal
from typing import Any


def make_equity_position(
    instrument_id: str = "INST_TEST_01",
    symbol: str = "AAPL",
    quantity: Decimal = Decimal("100"),
    price: Decimal = Decimal("150.00"),
    currency: str = "USD",
    fx_rate_to_base: Decimal = Decimal("1.0"),
) -> dict[str, Any]:
    """Build a synthetic position record with explicit Decimal precision and currency."""
    market_value_native = quantity * price
    market_value_base = market_value_native * fx_rate_to_base
    return {
        "instrument_id": instrument_id,
        "symbol": symbol,
        "quantity": quantity,
        "price": price,
        "currency": currency,
        "fx_rate_to_base": fx_rate_to_base,
        "market_value_native": market_value_native,
        "market_value_base": market_value_base,
    }


def make_mixed_portfolio() -> list[dict[str, Any]]:
    """Return a deterministic long/short multi-currency synthetic portfolio."""
    return [
        make_equity_position("INST_AAPL", "AAPL", Decimal("100"), Decimal("200.00"), "USD", Decimal("1.0")),
        make_equity_position("INST_MSFT", "MSFT", Decimal("-50"), Decimal("400.00"), "USD", Decimal("1.0")),
        make_equity_position("INST_REL", "RELIANCE.NS", Decimal("1000"), Decimal("2500.00"), "INR", Decimal("0.012")),
    ]
