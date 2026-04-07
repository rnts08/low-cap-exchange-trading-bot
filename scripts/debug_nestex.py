#!/usr/bin/env python3
"""Debug script to fetch and display Nestex balances and prices."""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests


def main():
    api_key = os.environ.get("NESTEX_API_KEY", "")
    api_secret = os.environ.get("NESTEX_API_SECRET", "")

    if not api_key or not api_secret:
        print(
            "Error: NESTEX_API_KEY and NESTEX_API_SECRET environment variables must be set"
        )
        sys.exit(1)

    public_base = "https://trade.nestex.one/api/cg"
    private_base = "https://trade.nestex.one/api/v2"
    rate_limit_seconds = 5.0

    last_private_call = 0.0

    def private_post(endpoint: str, payload: dict) -> dict:
        nonlocal last_private_call
        import time

        now = time.time()
        wait = rate_limit_seconds - (now - last_private_call)
        if wait > 0:
            time.sleep(wait)
        body = {"apikey": api_key, "apisecret": api_secret, **payload}
        resp = requests.post(f"{private_base}/{endpoint}", json=body, timeout=15)
        last_private_call = time.time()
        resp.raise_for_status()
        return resp.json()

    print("=" * 60)
    print("NESTEX API DEBUG SCRIPT")
    print("=" * 60)

    print("\n[1] Fetching balances...")
    try:
        balances_raw = private_post("balances", {})
        print(
            f"Raw API response (balances): {json.dumps(balances_raw, indent=2)[:2000]}"
        )
    except Exception as e:
        print(f"Error fetching balances: {e}")
        balances_raw = {}

    print("\n[2] Parsed balances (as received from API):")
    if balances_raw:
        bal = balances_raw.get("balances", {}) or balances_raw
        for asset, amount in bal.items():
            print(f"  {asset:10s} -> {amount!r}")
    else:
        print("  (no balances returned)")

    print("\n[3] Fetching tickers...")
    try:
        resp = requests.get(f"{public_base}/tickers", timeout=10)
        resp.raise_for_status()
        tickers_raw = resp.json()

        if isinstance(tickers_raw, dict):
            raw_tickers = (
                tickers_raw.get("ticker", [])
                or tickers_raw.get("data", [])
                or tickers_raw.get("tickers", [])
            )
        elif isinstance(tickers_raw, list):
            raw_tickers = tickers_raw
        else:
            raw_tickers = []

        print(f"  Total tickers: {len(raw_tickers)}")

        balance_symbols = set()
        if balances_raw:
            bal = balances_raw.get("balances", {}) or balances_raw
            for asset in bal:
                if asset and (isinstance(bal[asset], (int, float)) and bal[asset] > 0):
                    balance_symbols.add(asset.upper())

        print(f"  Tokens with balance: {balance_symbols}")
        print("\n  Matching tickers (first 10):")
        count = 0
        for t in raw_tickers:
            ticker_id = t.get("ticker_id") or t.get("pair") or t.get("symbol") or ""
            for sym in balance_symbols:
                if sym in ticker_id.upper():
                    print(f"    {ticker_id}: {json.dumps(t)[:200]}")
                    count += 1
                    if count >= 10:
                        break
            if count >= 10:
                break
        if count == 0:
            print("    (no matching tickers found)")

    except Exception as e:
        print(f"Error fetching tickers: {e}")

    print("\n[4] Fetching orderbook for OXG/USDT (if available)...")
    try:
        ticker_id = "OXG_USDT"
        resp = requests.get(
            f"{public_base}/orderbook",
            params={"ticker_id": ticker_id, "depth": 5},
            timeout=10,
        )
        resp.raise_for_status()
        ob = resp.json()
        print(f"  Raw orderbook response:")
        print(f"    ticker_id: {ob.get('ticker_id')}")
        print(f"    bids (first 3): {ob.get('bids', [])[:3]}")
        print(f"    asks (first 3): {ob.get('asks', [])[:3]}")
    except Exception as e:
        print(f"  Error fetching orderbook: {e}")

    print("\n[5] Fetching recent user trades...")
    try:
        trades_raw = private_post("trades", {})
        print(f"  Raw response: {json.dumps(trades_raw, indent=2)[:1500]}")
    except Exception as e:
        print(f"  Error fetching trades: {e}")

    print("\n" + "=" * 60)
    print("END OF DEBUG OUTPUT")
    print("=" * 60)


if __name__ == "__main__":
    main()
