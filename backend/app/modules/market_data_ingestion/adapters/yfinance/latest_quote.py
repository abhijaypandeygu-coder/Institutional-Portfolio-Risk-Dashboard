"""Latest provider quote, with its own timestamp and currency; independent of chart history."""
import asyncio
import math
import time
from datetime import datetime, timezone
import yfinance as yf

_cache = {}

def _fetch(symbol):
    ticker = yf.Ticker(symbol)
    info = ticker.get_info()

    def _valid(val):
        return val is not None and not isinstance(val, bool) and math.isfinite(float(val)) and float(val) > 0

    regular_price = info.get('regularMarketPrice')
    regular_time = info.get('regularMarketTime')

    if _valid(regular_price):
        price = float(regular_price)
        market_time = float(regular_time) if regular_time else 0.0
        session = 'REGULAR'
    else:
        fallback = info.get('currentPrice')
        if not _valid(fallback):
            raise ValueError('No valid latest quote')
        price = float(fallback)
        market_time = float(regular_time) if regular_time else 0.0
        session = 'UNKNOWN'

    # Keep extended-hours quote separate so the listed regular share price matches
    # market watch, daily history closes, and Alpha Vantage Global Quote.
    extended_candidates = []
    for price_key, time_key, ext_session in [('postMarketPrice', 'postMarketTime', 'POST'), ('preMarketPrice', 'preMarketTime', 'PRE')]:
        ext_price, ext_time = info.get(price_key), info.get(time_key)
        if _valid(ext_price):
            extended_candidates.append((float(ext_time) if ext_time else 0.0, float(ext_price), ext_session))
    extended_price = extended_session = extended_source_time = None
    if extended_candidates:
        ext_time, ext_price, ext_session = max(extended_candidates, key=lambda item: item[0])
        extended_price = float(ext_price)
        extended_session = ext_session
        extended_source_time = datetime.fromtimestamp(ext_time, timezone.utc).isoformat() if ext_time else None

    source_time = datetime.fromtimestamp(market_time, timezone.utc).isoformat() if market_time else None
    result = {'symbol': symbol, 'price': price, 'currency': info.get('currency'),
              'source_time': source_time, 'retrieved_at': datetime.now(timezone.utc).isoformat(),
              'status': 'available', 'session': session, 'source': 'Yahoo Finance via yfinance', 'quote_type': info.get('quoteType'),
              'market_state': info.get('marketState'), 'may_be_delayed': True}
    if extended_price is not None:
        result['extended_price'] = extended_price
        result['extended_session'] = extended_session
        result['extended_source_time'] = extended_source_time
    return result

async def latest_market_quote(symbol):
    cached = _cache.get(symbol)
    if cached and time.monotonic() - cached[0] < 30:
        return cached[1]
    try:
        result = await asyncio.wait_for(asyncio.to_thread(_fetch, symbol), 15)
    except Exception:
        return {'symbol': symbol, 'status': 'unavailable', 'price': None, 'error': 'Latest market quote is unavailable.'}
    if len(_cache) >= 128:
        _cache.pop(next(iter(_cache)))
    _cache[symbol] = (time.monotonic(), result)
    return result
