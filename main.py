"""
main.py — Entry point

Validates configuration, starts the WhatsApp webhook server,
then runs the async trading loop.
"""

import asyncio
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def _validate_config() -> None:
    """Fail fast if required env vars are missing."""
    import config  # noqa: F401 — importing triggers _require() checks


def main() -> None:
    logger.info("=== Dhan AI Trading Bot ===")

    try:
        _validate_config()
    except EnvironmentError as exc:
        logger.error("Configuration error: %s", exc)
        sys.exit(1)

    from trader import Trader
    import whatsapp_bot as wa

    trader = Trader()
    wa.start_webhook_server(trader, port=5001)

    try:
        asyncio.run(trader.run())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")
    except Exception as exc:
        logger.exception("Unexpected error: %s", exc)
        wa.send_error(str(exc))
        sys.exit(1)


if __name__ == "__main__":
    main()
