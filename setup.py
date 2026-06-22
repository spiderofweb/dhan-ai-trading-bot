"""
setup.py — One-time tool to look up Dhan security IDs for your watchlist symbols
and verify the mapping in dhan_client.py is correct.

Run once before going live:
    python setup.py
"""

import sys

from dhanhq import dhanhq

import config
from dhan_client import SYMBOL_TO_SECURITY_ID


def main():
    client = dhanhq(config.DHAN_CLIENT_ID, config.DHAN_ACCESS_TOKEN)
    print(f"\nWatchlist: {config.WATCHLIST}\n")
    print(f"{'Symbol':<15} {'Mapped ID':<15} {'Exchange':<10} {'LTP'}")
    print("-" * 55)

    all_ok = True
    for symbol in config.WATCHLIST:
        mapped_id = SYMBOL_TO_SECURITY_ID.get(symbol, "NOT MAPPED")
        if mapped_id == "NOT MAPPED":
            print(f"{symbol:<15} {'NOT MAPPED':<15}")
            all_ok = False
            continue

        try:
            resp = client.get_ltp_data(
                security_id=mapped_id,
                exchange_segment="NSE_EQ",
                instrument_type="EQUITY",
            )
            ltp = resp["data"]["last_price"]
            print(f"{symbol:<15} {mapped_id:<15} {'NSE_EQ':<10} ₹{ltp}")
        except Exception as exc:
            print(f"{symbol:<15} {mapped_id:<15} ERROR: {exc}")
            all_ok = False

    print()
    if all_ok:
        print("✅ All symbols verified. Ready to trade.")
    else:
        print("⚠️  Some symbols failed. Update SYMBOL_TO_SECURITY_ID in dhan_client.py.")
        print("   Search for IDs at: https://images.dhan.co/api-data/api-scrip-master.csv")
        sys.exit(1)


if __name__ == "__main__":
    main()
