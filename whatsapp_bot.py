"""
whatsapp_bot.py — WhatsApp notifications + inbound command handler via Twilio

Outbound: push alerts (trade signals, P&L summary) via Twilio REST API.
Inbound:  a lightweight Flask webhook receives commands typed in WhatsApp.
          Supported commands:
            /status   — open positions & today's P&L
            /pause    — pause trading
            /resume   — resume trading
            /squareoff — emergency close all positions
            /pnl      — today's P&L
            /help     — show available commands

Run the webhook server in a background thread alongside the trader.
For local testing, expose it with: ngrok http 5001
Then set your Twilio sandbox webhook URL to: https://<ngrok-url>/whatsapp
"""

import logging
import threading
from typing import TYPE_CHECKING

from flask import Flask, request
from twilio.rest import Client
from twilio.twiml.messaging_response import MessagingResponse

import config

if TYPE_CHECKING:
    from trader import Trader

logger = logging.getLogger(__name__)

_twilio = Client(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)

app = Flask(__name__)
_trader_ref: "Trader | None" = None


# ── Outbound helpers ──────────────────────────────────────────────────────────


def send(message: str) -> None:
    """Send a WhatsApp message to the configured number."""
    try:
        _twilio.messages.create(
            from_=config.TWILIO_WHATSAPP_FROM,
            to=config.WHATSAPP_TO,
            body=message,
        )
        logger.debug("WhatsApp sent: %s", message[:80])
    except Exception as exc:
        logger.error("WhatsApp send failed: %s", exc)


def send_signal_alert(symbol: str, signal: dict, order_id: str) -> None:
    emoji = "🟢" if signal["signal"] == "BUY" else "🔴"
    mode = "📝 PAPER" if config.TRADE_MODE.upper() == "PAPER" else "💰 LIVE"
    msg = (
        f"{emoji} *{signal['signal']} {symbol}* [{mode}]\n"
        f"Confidence: {signal['confidence']}%\n"
        f"Entry: ₹{signal['entry']:.2f}\n"
        f"Stop-Loss: ₹{signal['stop_loss']:.2f}\n"
        f"Target: ₹{signal['target']:.2f}\n"
        f"Reason: {signal.get('reasoning', '–')}\n"
        f"Order ID: {order_id}"
    )
    send(msg)


def send_pnl_summary(pnl: float, trades: int) -> None:
    emoji = "✅" if pnl >= 0 else "❌"
    send(
        f"{emoji} *Daily P&L Summary*\n"
        f"Net P&L: ₹{pnl:+.2f}\n"
        f"Trades today: {trades}"
    )


def send_squareoff_notice(count: int) -> None:
    send(f"⏹ *Square-off complete* — {count} position(s) closed.")


def send_error(msg: str) -> None:
    send(f"⚠️ Error: {msg}")


# ── Inbound webhook ───────────────────────────────────────────────────────────


@app.route("/whatsapp", methods=["POST"])
def whatsapp_webhook():
    incoming = (request.form.get("Body") or "").strip().lower()
    resp = MessagingResponse()
    msg = resp.message()

    if _trader_ref is None:
        msg.body("⚠️ Trader not initialised yet.")
        return str(resp)

    if incoming in ("/help", "help"):
        msg.body(
            "*Trading Bot Commands*\n"
            "/status    — positions & P&L\n"
            "/pause     — pause trading\n"
            "/resume    — resume trading\n"
            "/squareoff — close all positions\n"
            "/pnl       — today's P&L\n"
            "/help      — this message"
        )

    elif incoming == "/status":
        positions = _trader_ref.open_positions
        pnl = _trader_ref.dhan.get_daily_pnl()
        if positions:
            lines = [f"*Open Positions ({len(positions)})*"]
            for sym, info in positions.items():
                lines.append(
                    f"• {sym}: {info['side']} {info['qty']} @ ₹{info['entry']:.2f}"
                )
            lines.append(f"\nP&L: ₹{pnl:+.2f}")
            msg.body("\n".join(lines))
        else:
            msg.body(f"No open positions.\nP&L: ₹{pnl:+.2f}")

    elif incoming == "/pause":
        _trader_ref.paused = True
        msg.body("⏸ Trading paused.")

    elif incoming == "/resume":
        _trader_ref.paused = False
        msg.body("▶️ Trading resumed.")

    elif incoming == "/squareoff":
        count = _trader_ref.dhan.square_off_all()
        _trader_ref.open_positions.clear()
        msg.body(f"⏹ Squared off {count} position(s).")

    elif incoming == "/pnl":
        pnl = _trader_ref.dhan.get_daily_pnl()
        emoji = "✅" if pnl >= 0 else "❌"
        msg.body(f"{emoji} Today's P&L: ₹{pnl:+.2f}")

    else:
        msg.body("Unknown command. Send /help for the list of commands.")

    return str(resp)


# ── Background server ─────────────────────────────────────────────────────────


def start_webhook_server(trader: "Trader", port: int = 5001) -> None:
    """Start the Flask webhook server in a daemon thread."""
    global _trader_ref
    _trader_ref = trader

    def _run():
        log = logging.getLogger("werkzeug")
        log.setLevel(logging.WARNING)
        app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)

    thread = threading.Thread(target=_run, daemon=True, name="whatsapp-webhook")
    thread.start()
    logger.info("WhatsApp webhook server started on port %d", port)
