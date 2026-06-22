"""
gemini_strategy.py — Technical indicator computation + Gemini 1.5 Flash signal engine

Signal schema returned by analyse():
    {
        "signal":     "BUY" | "SELL" | "HOLD",
        "confidence": 0–100,      # Gemini's stated confidence %
        "entry":      float,      # Suggested entry price
        "stop_loss":  float,      # Suggested stop-loss price
        "target":     float,      # Suggested target price
        "reasoning":  str,        # One-line rationale
    }
"""

import json
import logging
import math
from typing import Optional

from google import genai
from google.genai import types

import config

logger = logging.getLogger(__name__)

_client = genai.Client(api_key=config.GEMINI_API_KEY)

# ── Technical indicator helpers ───────────────────────────────────────────────


def _ema(values: list[float], period: int) -> list[float]:
    if len(values) < period:
        return []
    k = 2 / (period + 1)
    result = [sum(values[:period]) / period]
    for v in values[period:]:
        result.append(v * k + result[-1] * (1 - k))
    return result


def _rsi(closes: list[float], period: int = 14) -> Optional[float]:
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def _macd(closes: list[float]) -> dict:
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    if not ema12 or not ema26:
        return {}
    # Align lengths
    diff = len(ema12) - len(ema26)
    ema12 = ema12[diff:]
    macd_line = [a - b for a, b in zip(ema12, ema26)]
    signal_line = _ema(macd_line, 9)
    if not signal_line:
        return {}
    histogram = macd_line[-len(signal_line):]
    return {
        "macd": round(macd_line[-1], 4),
        "signal": round(signal_line[-1], 4),
        "histogram": round(histogram[-1], 4),
    }


def _bollinger(closes: list[float], period: int = 20, std_mult: float = 2.0) -> dict:
    if len(closes) < period:
        return {}
    window = closes[-period:]
    mean = sum(window) / period
    variance = sum((x - mean) ** 2 for x in window) / period
    std = math.sqrt(variance)
    return {
        "upper": round(mean + std_mult * std, 2),
        "middle": round(mean, 2),
        "lower": round(mean - std_mult * std, 2),
    }


def _atr(candles: list[dict], period: int = 14) -> Optional[float]:
    if len(candles) < period + 1:
        return None
    trs = []
    for i in range(1, len(candles)):
        high = candles[i]["high"]
        low = candles[i]["low"]
        prev_close = candles[i - 1]["close"]
        trs.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
    return round(sum(trs[-period:]) / period, 2)


def compute_indicators(candles: list[dict]) -> dict:
    """Return dict of all indicators from a list of OHLCV candles."""
    closes = [c["close"] for c in candles]
    ema9 = _ema(closes, 9)
    ema21 = _ema(closes, 21)
    ema50 = _ema(closes, 50)
    return {
        "last_close": closes[-1] if closes else None,
        "rsi_14": _rsi(closes),
        "macd": _macd(closes),
        "ema9": round(ema9[-1], 2) if ema9 else None,
        "ema21": round(ema21[-1], 2) if ema21 else None,
        "ema50": round(ema50[-1], 2) if ema50 else None,
        "bollinger": _bollinger(closes),
        "atr_14": _atr(candles),
        "volume_last": candles[-1]["volume"] if candles else None,
        "volume_avg_20": (
            round(sum(c["volume"] for c in candles[-20:]) / min(20, len(candles)), 0)
            if candles else None
        ),
    }


# ── Gemini prompt & parsing ───────────────────────────────────────────────────

_PROMPT_TEMPLATE = """
You are an expert intraday stock trader for NSE India (NSE equities, MIS intraday).
Analyse the following technical indicators for {symbol} and provide a trading signal.

## Indicators (5-minute candles)
{indicators_json}

## Rules
- Trade only during 9:30 AM – 3:20 PM IST.
- This is INTRADAY — all positions must be squared off by 3:20 PM.
- Use RSI, MACD, EMA crossovers, Bollinger Bands, and ATR for your analysis.
- Only give BUY or SELL signals with confidence >= 60%. Otherwise HOLD.

## Response format (JSON only, no markdown, no extra text)
{{
  "signal": "BUY" | "SELL" | "HOLD",
  "confidence": <integer 0-100>,
  "entry": <float>,
  "stop_loss": <float>,
  "target": <float>,
  "reasoning": "<one line>"
}}
""".strip()


def analyse(symbol: str, candles: list[dict]) -> Optional[dict]:
    """
    Run Gemini strategy on the given candles.
    Returns signal dict or None on failure.
    """
    if len(candles) < 30:
        logger.warning("%s: not enough candles (%d)", symbol, len(candles))
        return None

    indicators = compute_indicators(candles)
    prompt = _PROMPT_TEMPLATE.format(
        symbol=symbol,
        indicators_json=json.dumps(indicators, indent=2),
    )

    try:
        response = _client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
        )
        raw = response.text.strip()
        # Strip markdown fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        signal = json.loads(raw.strip())
        # Validate required keys
        for key in ("signal", "confidence", "entry", "stop_loss", "target"):
            if key not in signal:
                raise ValueError(f"Missing key: {key}")
        signal["signal"] = signal["signal"].upper()
        signal["confidence"] = int(signal["confidence"])
        return signal
    except Exception as exc:
        logger.error("Gemini analysis for %s failed: %s", symbol, exc)
        return None
