"""Unit tests for M03-M06 Data, Reference, Corporate Actions, FX & Calendar calculations."""
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import pytest

from backend.app.modules.instrument_reference_data.corporate_actions.calculations.dividend_calculator import (
    compute_cash_dividend_factor,
)
from backend.app.modules.instrument_reference_data.price_reference.calculations.currency_conversion import (
    convert_currency_price,
)
from backend.app.modules.instrument_reference_data.trading_calendar.calculations.local_to_utc import (
    get_utc_offset_str,
    local_to_utc,
    utc_to_local,
)
from backend.app.modules.market_data_quality.price_validation.framework.math_utils import (
    calculate_absolute_difference,
    calculate_cross_source_discrepancy,
    calculate_percentage_change,
    count_decimal_places,
    is_ohlc_structurally_valid,
    is_tick_size_valid,
    to_decimal,
)
from backend.tests.utils.assertions import assert_decimal_equal


@pytest.mark.unit
@pytest.mark.financial_precision
@pytest.mark.validation
def test_to_decimal_parses_valid_and_rejects_malformed():
    assert_decimal_equal(to_decimal("123.4500"), Decimal("123.4500"))
    assert_decimal_equal(to_decimal(Decimal("0.0001")), Decimal("0.0001"))
    for bad in (None, "", "   ", "NaN", "inf", "-inf", "abc", Decimal("NaN"), Decimal("Infinity")):
        assert to_decimal(bad) is None


@pytest.mark.unit
@pytest.mark.calculation
def test_price_change_and_cross_source_discrepancy_boundaries():
    assert_decimal_equal(calculate_percentage_change(Decimal("110"), Decimal("100")), Decimal("10"))
    assert calculate_percentage_change(Decimal("110"), Decimal("0")) is None
    assert calculate_percentage_change(Decimal("110"), Decimal("-5")) is None
    assert_decimal_equal(calculate_absolute_difference(Decimal("99.50"), Decimal("100.00")), Decimal("0.50"))

    diff, pct = calculate_cross_source_discrepancy(Decimal("100.00"), Decimal("102.00"))
    assert_decimal_equal(diff, Decimal("2.00"))
    assert_decimal_equal(pct, (Decimal("2.00") / Decimal("102.00")) * Decimal("100"))

    zero_diff, zero_pct = calculate_cross_source_discrepancy(Decimal("0"), Decimal("0"))
    assert_decimal_equal(zero_diff, Decimal("0"))
    assert zero_pct is None


@pytest.mark.unit
@pytest.mark.financial_precision
def test_tick_size_decimal_places_and_ohlc_validation():
    assert is_tick_size_valid(Decimal("100.05"), Decimal("0.05")) is True
    assert is_tick_size_valid(Decimal("100.03"), Decimal("0.05")) is False
    assert is_tick_size_valid(Decimal("100.00"), Decimal("0")) is False
    assert count_decimal_places(Decimal("100.1250")) == 4
    assert count_decimal_places(Decimal("100")) == 0

    ok, err = is_ohlc_structurally_valid(Decimal("100"), Decimal("105"), Decimal("99"), Decimal("103"))
    assert ok is True and err is None

    bad_open, msg1 = is_ohlc_structurally_valid(Decimal("0"), Decimal("105"), Decimal("99"), Decimal("103"))
    assert bad_open is False and "Open" in msg1

    bad_hl, msg2 = is_ohlc_structurally_valid(Decimal("100"), Decimal("98"), Decimal("99"), Decimal("100"))
    assert bad_hl is False and "High" in msg2


@pytest.mark.unit
@pytest.mark.financial_precision
def test_convert_currency_price_directions_and_errors():
    # 100 INR * 0.012 USD/INR = 1.200000 USD
    usd = convert_currency_price(Decimal("100"), Decimal("0.012"), direction="SOURCE_TO_TARGET", decimal_places=4)
    assert_decimal_equal(usd, Decimal("1.2000"))

    # Round-trip TARGET_TO_SOURCE: 1.2000 / 0.012 = 100.0000
    inr = convert_currency_price(usd, Decimal("0.012"), direction="TARGET_TO_SOURCE", decimal_places=4)
    assert_decimal_equal(inr, Decimal("100.0000"))

    # Zero price is allowed
    assert_decimal_equal(convert_currency_price(Decimal("0"), Decimal("83.5")), Decimal("0.000000"))

    with pytest.raises(ValueError, match="negative"):
        convert_currency_price(Decimal("-1"), Decimal("1.0"))
    with pytest.raises(ValueError, match="strictly positive"):
        convert_currency_price(Decimal("10"), Decimal("0"))
    with pytest.raises(ValueError, match="Invalid conversion direction"):
        convert_currency_price(Decimal("10"), Decimal("1.0"), direction="SIDEWAYS")


@pytest.mark.unit
def test_timezone_local_to_utc_dst_and_offsets():
    # NSE IST (+05:30): 09:15 IST -> 03:45 UTC
    ist_naive = datetime(2026, 1, 15, 9, 15)
    utc_dt = local_to_utc(ist_naive, "Asia/Kolkata")
    assert utc_dt.tzinfo == ZoneInfo("UTC")
    assert utc_dt.hour == 3 and utc_dt.minute == 45
    assert get_utc_offset_str(ist_naive, "Asia/Kolkata") == "+05:30"

    # Round-trip back to IST
    back = utc_to_local(utc_dt, "Asia/Kolkata")
    assert back.hour == 9 and back.minute == 15

    # NYSE DST: winter (-05:00) vs summer (-04:00)
    assert get_utc_offset_str(datetime(2026, 1, 15, 9, 30), "America/New_York") == "-05:00"
    assert get_utc_offset_str(datetime(2026, 7, 15, 9, 30), "America/New_York") == "-04:00"

    with pytest.raises(ZoneInfoNotFoundError):
        local_to_utc(ist_naive, "Invalid/Timezone")


@pytest.mark.unit
@pytest.mark.calculation
@pytest.mark.financial_precision
def test_compute_cash_dividend_factor_gross_net_and_invalid():
    gross = compute_cash_dividend_factor(Decimal("100.00"), Decimal("5.00"), withholding_tax_rate=Decimal("0.20"), use_net_basis=False)
    assert_decimal_equal(gross["effective_dividend"], Decimal("5.00"))
    assert_decimal_equal(gross["price_factor"], Decimal("0.950000000000"))
    assert_decimal_equal(gross["quantity_factor"], Decimal("1.000000000000"))

    net = compute_cash_dividend_factor(Decimal("100.00"), Decimal("5.00"), withholding_tax_rate=Decimal("0.20"), use_net_basis=True)
    assert_decimal_equal(net["effective_dividend"], Decimal("4.00"))
    assert_decimal_equal(net["price_factor"], Decimal("0.960000000000"))

    zero_div = compute_cash_dividend_factor(Decimal("100.00"), Decimal("0"))
    assert_decimal_equal(zero_div["price_factor"], Decimal("1.000000000000"))

    with pytest.raises(ValueError, match="strictly positive"):
        compute_cash_dividend_factor(Decimal("0"), Decimal("1.00"))
    with pytest.raises(ValueError, match="negative"):
        compute_cash_dividend_factor(Decimal("100"), Decimal("-1.00"))
    with pytest.raises(ValueError, match="exceeds or equals"):
        compute_cash_dividend_factor(Decimal("10.00"), Decimal("10.00"))
