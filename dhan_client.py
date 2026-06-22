"""
dhan_client.py — Dhan API wrapper
Wraps dhanhq library for order management, LTP, OHLCV candles, and square-off.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from dhanhq import dhanhq, DhanContext

import config

logger = logging.getLogger(__name__)

# Exchange / segment constants
NSE_EQ = "NSE_EQ"
NSE_FNO = "NSE_FNO"

# Map NSE symbol → Dhan security ID (populate via setup.py)
SYMBOL_TO_SECURITY_ID: dict[str, str] = {
    "RELIANCE": "2885",
    "TCS": "11536",
    "INFY": "1594",
    "HDFCBANK": "1333",
    "ICICIBANK": "4963",
    "SBIN": "3045",
    "WIPRO": "3787",
    "AXISBANK": "5900",
    "KOTAKBANK": "1922",
    "BAJFINANCE": "317",
}


class DhanClient:
    def __init__(self) -> None:
        ctx = DhanContext(config.DHAN_CLIENT_ID, config.DHAN_ACCESS_TOKEN)
        self.client = dhanhq(ctx)
        self.paper_mode = config.TRADE_MODE.upper() == "PAPER"

    # ── Quotes ────────────────────────────────────────────────────────────────

    def get_ltp(self, symbol: str) -> Optional[float]:
        """Return last traded price for a NSE equity symbol."""
        sec_id = SYMBOL_TO_SECURITY_ID.get(symbol)
        if not sec_id:
            logger.warning("No security ID mapped for %s", symbol)
            return None
        try:
            resp = self.client.ohlc_data({NSE_EQ: [int(sec_id)]})
            data = resp.get("data", {}).get(NSE_EQ, {}).get(sec_id) or \
                   resp.get("data", {}).get(NSE_EQ, {}).get(int(sec_id), {})
            return float(data.get("last_price") or data.get("ltp", 0))
        except Exception as exc:
            logger.error("get_ltp(%s) failed: %s", symbol, exc)
            return None

    def get_candles(
        self,
        symbol: str,
        interval: str = "5",
        lookback_days: int = 3,
    ) -> list[dict]:
        """
        Return OHLCV candles as a list of dicts.
        interval: "1" | "5" | "15" | "25" | "60" (minutes) | "D" (daily)
        """
        sec_id = SYMBOL_TO_SECURITY_ID.get(symbol)
        if not sec_id:
            return []
        try:
            today = datetime.now()
            from_date = (today - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
            to_date = today.strftime("%Y-%m-%d")
            resp = self.client.intraday_minute_data(
                security_id=int(sec_id),
                exchange_segment=NSE_EQ,
                instrument_type="EQUITY",
                from_date=from_date,
                to_date=to_date,
                interval=int(interval),
            )
            candles = resp.get("data", {}).get("candles", []) or resp.get("data", [])
            result = []
            for c in candles:
                # candle format: [timestamp, open, high, low, close, volume]
                result.append(
                    {
                        "time": c[0],
                        "open": float(c[1]),
                        "high": float(c[2]),
                        "low": float(c[3]),
                        "close": float(c[4]),
                        "volume": int(c[5]),
                    }
                )
            return result
        except Exception as exc:
            logger.error("get_candles(%s) failed: %s", symbol, exc)
            return []

    # ── Orders ────────────────────────────────────────────────────────────────

    def place_order(
        self,
        symbol: str,
        side: str,          # "BUY" | "SELL"
        quantity: int,
        order_type: str = "MARKET",
        price: float = 0.0,
    ) -> Optional[str]:
        """
        Place an intraday MIS order. Returns order_id or None.
        In PAPER mode, logs the order without hitting the API.
        """
        sec_id = SYMBOL_TO_SECURITY_ID.get(symbol)
        if not sec_id:
            logger.error("Cannot place order — no security ID for %s", symbol)
            return None

        if self.paper_mode:
            order_id = f"PAPER-{symbol}-{int(datetime.now().timestamp())}"
            logger.info(
                "[PAPER] %s %d %s @ %s → %s",
                side, quantity, symbol, order_type, order_id,
            )
            return order_id

        try:
            transaction_type = (
                dhanhq.BUY if side.upper() == "BUY" else dhanhq.SELL
            )
            resp = self.client.place_order(
                security_id=sec_id,
                exchange_segment=NSE_EQ,
                transaction_type=transaction_type,
                quantity=quantity,
                order_type=dhanhq.MARKET if order_type == "MARKET" else dhanhq.LIMIT,
                product_type=dhanhq.INTRA,
                price=price,
            )
            order_id = str(resp.get("data", {}).get("orderId", ""))
            logger.info("Order placed: %s %d %s → %s", side, quantity, symbol, order_id)
            return order_id
        except Exception as exc:
            logger.error("place_order(%s %s) failed: %s", side, symbol, exc)
            return None

    # ── Positions ─────────────────────────────────────────────────────────────

    def get_positions(self) -> list[dict]:
        """Return list of open intraday positions."""
        if self.paper_mode:
            return []
        try:
            resp = self.client.get_positions()
            return resp.get("data", [])
        except Exception as exc:
            logger.error("get_positions failed: %s", exc)
            return []

    def square_off_all(self) -> int:
        """Close all open intraday positions. Returns count of positions closed."""
        positions = self.get_positions()
        closed = 0
        for pos in positions:
            qty = int(pos.get("netQty", 0))
            if qty == 0:
                continue
            side = "SELL" if qty > 0 else "BUY"
            symbol = pos.get("tradingSymbol", "")
            # Derive security ID from position if not in our map
            sec_id = pos.get("securityId") or SYMBOL_TO_SECURITY_ID.get(symbol)
            if not sec_id:
                continue
            order_id = self.place_order(symbol, side, abs(qty))
            if order_id:
                closed += 1
        return closed

    # ── P&L ───────────────────────────────────────────────────────────────────

    def get_daily_pnl(self) -> float:
        """Return realised + unrealised intraday P&L in INR."""
        if self.paper_mode:
            return 0.0
        try:
            positions = self.get_positions()
            total = sum(float(p.get("unrealizedProfit", 0)) for p in positions)
            # Add realised from today's trades
            trades = self.client.get_trade_book()
            for t in trades.get("data", []):
                total += float(t.get("realizedProfit", 0))
            return round(total, 2)
        except Exception as exc:
            logger.error("get_daily_pnl failed: %s", exc)
            return 0.0
