"""
config.py — Load all settings from environment / .env file
"""

import os
from dotenv import load_dotenv

load_dotenv()


def _require(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(f"Missing required env var: {key}")
    return val


# ── Dhan ─────────────────────────────────────────────────────────────────────
DHAN_CLIENT_ID: str = _require("DHAN_CLIENT_ID")
DHAN_ACCESS_TOKEN: str = _require("DHAN_ACCESS_TOKEN")

# ── WhatsApp (Twilio) ─────────────────────────────────────────────────────────
TWILIO_ACCOUNT_SID: str = _require("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN: str = _require("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_FROM: str = _require("TWILIO_WHATSAPP_FROM")  # e.g. whatsapp:+14155238886
WHATSAPP_TO: str = _require("WHATSAPP_TO")                    # e.g. whatsapp:+91XXXXXXXXXX

# ── Gemini ────────────────────────────────────────────────────────────────────
GEMINI_API_KEY: str = _require("GEMINI_API_KEY")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

# ── Trading ───────────────────────────────────────────────────────────────────
TRADE_MODE: str = os.getenv("TRADE_MODE", "PAPER")          # PAPER | LIVE
MIN_CONFIDENCE: float = float(os.getenv("MIN_CONFIDENCE", "65"))   # %
MAX_POSITIONS: int = int(os.getenv("MAX_POSITIONS", "3"))
CAPITAL_PER_TRADE: float = float(os.getenv("CAPITAL_PER_TRADE", "10000"))  # INR
POLL_INTERVAL_SEC: int = int(os.getenv("POLL_INTERVAL_SEC", "60"))

# ── Market hours (IST, 24-h) ──────────────────────────────────────────────────
MARKET_OPEN_H: int = int(os.getenv("MARKET_OPEN_H", "9"))
MARKET_OPEN_M: int = int(os.getenv("MARKET_OPEN_M", "30"))
SQUAREOFF_H: int = int(os.getenv("SQUAREOFF_H", "15"))
SQUAREOFF_M: int = int(os.getenv("SQUAREOFF_M", "20"))
MARKET_CLOSE_H: int = int(os.getenv("MARKET_CLOSE_H", "15"))
MARKET_CLOSE_M: int = int(os.getenv("MARKET_CLOSE_M", "30"))

# ── Watchlist ─────────────────────────────────────────────────────────────────
WATCHLIST: list[str] = [
    s.strip()
    for s in os.getenv("WATCHLIST", "RELIANCE,TCS,INFY,HDFCBANK,ICICIBANK").split(",")
    if s.strip()
]
