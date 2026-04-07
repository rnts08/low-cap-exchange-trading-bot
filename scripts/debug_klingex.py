#!/usr/bin/env python3
"""Debug script to fetch and display Klingex balances and prices."""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests


def main():
    api_key = os.environ.get("KLINGEX_API_KEY", "")
    if not api_key:
        print("Error: KLINGEX_API_KEY environment variable not set")
        sys.exit(1)

    base_url = "https://api.klingex.io"
    headers = {
        "User-Agent": "nestex-market-maker/1.0",
        "Content-Type": "application/json",
        "X-API-Key": api_key,
    }

    print("=" * 60)
    print("KLINGEX API DEBUG SCRIPT")
    print("=" * 60)

    print("\n[1] Fetching user balances...")
    try:
        resp = requests.get(
            f"{base_url}/api/user-balances", headers=headers, timeout=30
        )
        resp.raise_for_status()
        balances_raw = resp.json()
        print(
            f"Raw API response (balances): {json.dumps(balances_raw, indent=2)[:2000]}"
        )
    except Exception as e:
        print(f"Error fetching balances: {e}")
        balances_raw = []

    print("\n[2] Parsed balances (as received from API):")
    if balances_raw:
        for entry in balances_raw:
            symbol = entry.get("symbol") or entry.get("asset", "UNKNOWN")
            available = entry.get("available") or entry.get("balance", 0)
            locked = entry.get("locked") or entry.get("hold", 0)
            print(
                f"  {symbol:10s} | available: {available!r:>20s} | locked: {locked!r:>20s}"
            )
    else:
        print("  (no balances returned)")

    print("\n[3] Fetching tickers for markets with balance tokens...")
    if balances_raw:
        try:
            resp = requests.get(f"{base_url}/api/tickers", timeout=30)
            resp.raise_for_status()
            tickers_raw = resp.json()
        except Exception as e:
            print(f"Error fetching tickers: {e}")
            tickers_raw = []

        balance_symbols = set()
        for entry in balances_raw:
            sym = (entry.get("symbol") or entry.get("asset") or "").upper()
            if sym:
                balance_symbols.add(sym)

        print(f"\nTokens with balance: {balance_symbols}")
        print("\n[4] Matching tickers (showing raw API values):")

        matched = False
        for ticker in tickers_raw or []:
            ticker_id = ticker.get("ticker_id") or ticker.get("tickerId", "")
            for sym in balance_symbols:
                if sym in ticker_id.upper().replace("_", "/"):
                    print(f"  {ticker_id:20s} -> {json.dumps(ticker)[:200]}")
                    matched = True
                    break

        if not matched:
            print("  (no matching tickers found)")
            print("\n  All tickers (first 20):")
            for t in (tickers_raw or [])[:20]:
                print(f"    {t.get('ticker_id') or t.get('tickerId')}")

    print("\n[5] Testing market lookup for a known pair...")
    try:
        markets_resp = requests.get(f"{base_url}/api/markets", timeout=30)
        markets_resp.raise_for_status()
        markets = markets_resp.json()

        for sym in ["OXG", "NEX", "BTC", "ETH", "USDT"]:
            for m in markets or []:
                base = m.get("base_asset_symbol", "").upper()
                quote = m.get("quote_asset_symbol", "").upper()
                if base == sym or quote == sym:
                    print(f"  Market found: {base}/{quote} (id={m.get('id')})")
                    break
    except Exception as e:
        print(f"Error fetching markets: {e}")

    print("\n[6] Fetching orderbook for OXG/USDT (if exists)...")
    try:
        markets_resp = requests.get(f"{base_url}/api/markets", timeout=30)
        markets_resp.raise_for_status()
        markets = markets_resp.json()

        oxg_market = None
        for m in markets:
            base = m.get("base_asset_symbol", "")
            quote = m.get("quote_asset_symbol", "")
            if base.upper() == "OXG" and quote.upper() == "USDT":
                oxg_market = m
                break

        if oxg_market:
            market_id = oxg_market.get("id")
            print(f"  OXG/USDT market ID: {market_id}")

            ob_resp = requests.get(
                f"{base_url}/api/orderbook",
                params={"marketId": market_id, "isCmc": "false"},
                timeout=30,
            )
            ob_resp.raise_for_status()
            ob = ob_resp.json()
            print(f"  Raw orderbook response:")
            print(f"    bids (first 3): {ob.get('bids', [])[:3]}")
            print(f"    asks (first 3): {ob.get('asks', [])[:3]}")
        else:
            print("  OXG/USDT market not found")

    except Exception as e:
        print(f"Error fetching orderbook: {e}")

    print("\n" + "=" * 60)
    print("END OF DEBUG OUTPUT")
    print("=" * 60)


if __name__ == "__main__":
    main()
