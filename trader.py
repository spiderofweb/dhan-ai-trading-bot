"""
trader.py — Main trading loop

Schedule:
  9:30 AM  → scan starts, Gemini analyses each watchlist symbol every POLL_INTERVAL_SEC
  3:20 PM  → auto square-off all open positions
  3:30 PM  → daily P&L summary sent to WhatsApp, loop exits

Mon–Sat only (Dhan supports Saturday sessions on some exchanges).
"""

import asyncio
import logging
import math
from datetime import datetime, time

import config
import gemini_strategy as strategy
import whatsapp_bot as wa
from dhan_client import DhanClient

logger = logging.getLogger(__name__)

MARKET_OPEN = time(config.MARKET_OPEN_H, config.MARKET_OPEN_M)
SQUAREOFF_TIME = time(config.SQUAREOFF_H, config.SQUAREOFF_M)
MARKET_CLOSE = time(config.MARKET_CLOSE_H, config.MARKET_CLOSE_M)


class Trader:
    def __init__(self) -> None:
        self.dhan = DhanClient()
        self.paused: bool = False
        self.open_positions: dict[str, dict] = {}   # symbol → {side, qty, entry, order_id}
        self.trades_today: int = 0
        self._squaredoff: bool = False

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _now() -> datetime:
        return datetime.now()

    @staticmethod
    def _market_day() -> bool:
        """True on Mon–Sat."""
        return datetime.now().weekday() < 6  # 0=Mon … 5=Sat

    def _in_trading_window(self) -> bool:
        now_t = self._now().time()
        return MARKET_OPEN <= now_t < SQUAREOFF_TIME

    def _past_squareoff(self) -> bool:
        return self._now().time() >= SQUAREOFF_TIME

    def _calc_qty(self, price: float) -> int:
        """Whole shares that fit within CAPITAL_PER_TRADE."""
        if price <= 0:
            return 0
        return max(1, math.floor(config.CAPITAL_PER_TRADE / price))

    # ── Core logic ────────────────────────────────────────────────────────────

    async def _analyse_and_trade(self, symbol: str) -> None:
        """Fetch candles, run Gemini, place order if signal is strong enough."""
        if symbol in self.open_positions:
            logger.debug("Already in position for %s, skipping", symbol)
            return

        candles = await asyncio.to_thread(self.dhan.get_candles, symbol, "5", 3)
        if not candles:
            logger.warning("No candles for %s", symbol)
            return

        signal = await asyncio.to_thread(strategy.analyse, symbol, candles)
        if signal is None:
            return

        action = signal["signal"]
        confidence = signal["confidence"]

        logger.info(
            "%s → %s (conf=%d%%) entry=%.2f sl=%.2f tgt=%.2f",
            symbol, action, confidence, signal["entry"], signal["stop_loss"], signal["target"],
        )

        if action == "HOLD" or confidence < config.MIN_CONFIDENCE:
            return

        if len(self.open_positions) >= config.MAX_POSITIONS:
            logger.info("Max positions (%d) reached, skipping %s", config.MAX_POSITIONS, symbol)
            return

        ltp = await asyncio.to_thread(self.dhan.get_ltp, symbol)
        qty = self._calc_qty(ltp or signal["entry"])
        if qty == 0:
            return

        order_id = await asyncio.to_thread(
            self.dhan.place_order, symbol, action, qty
        )
        if order_id:
            self.open_positions[symbol] = {
                "side": action,
                "qty": qty,
                "entry": ltp or signal["entry"],
                "order_id": order_id,
            }
            self.trades_today += 1
            wa.send_signal_alert(symbol, signal, order_id)

    async def _squareoff_all(self) -> None:
        if self._squaredoff:
            return
        self._squaredoff = True
        logger.info("3:20 PM — squaring off all positions")
        count = await asyncio.to_thread(self.dhan.square_off_all)
        self.open_positions.clear()
        wa.send_squareoff_notice(count)

    async def _send_eod_summary(self) -> None:
        pnl = await asyncio.to_thread(self.dhan.get_daily_pnl)
        wa.send_pnl_summary(pnl, self.trades_today)

    # ── Main loop ─────────────────────────────────────────────────────────────

    async def run(self) -> None:
        logger.info(
            "Trader started | mode=%s | watchlist=%s",
            config.TRADE_MODE, config.WATCHLIST,
        )
        wa.send(
            f"🤖 *Trading Bot Started*\n"
            f"Mode: {config.TRADE_MODE}\n"
            f"Watchlist: {', '.join(config.WATCHLIST)}\n"
            f"Min confidence: {config.MIN_CONFIDENCE}%"
        )

        eod_sent = False

        while True:
            now = self._now()

            # Only run on trading days
            if not self._market_day():
                logger.info("Non-trading day (%s). Sleeping 1 hour.", now.strftime("%A"))
                await asyncio.sleep(3600)
                continue

            now_t = now.time()

            # Before market open — wait
            if now_t < MARKET_OPEN:
                wait_sec = (
                    datetime.combine(now.date(), MARKET_OPEN) - now
                ).seconds
                logger.info("Market opens in %d min. Waiting…", wait_sec // 60)
                await asyncio.sleep(min(wait_sec, 300))
                continue

            # Auto square-off
            if now_t >= SQUAREOFF_TIME and not self._squaredoff:
                await self._squareoff_all()

            # EOD summary + exit
            if now_t >= MARKET_CLOSE:
                if not eod_sent:
                    await self._send_eod_summary()
                    eod_sent = True
                logger.info("Market closed. Trader shutting down for today.")
                break

            # Active trading window
            if self._in_trading_window() and not self.paused:
                tasks = [
                    self._analyse_and_trade(symbol)
                    for symbol in config.WATCHLIST
                ]
                await asyncio.gather(*tasks, return_exceptions=True)
            elif self.paused:
                logger.info("Trading paused.")

            await asyncio.sleep(config.POLL_INTERVAL_SEC)
