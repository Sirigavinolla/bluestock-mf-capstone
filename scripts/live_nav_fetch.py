"""Day 1 - Fetch live NAV history from the mfapi.in REST API.

Fetches HDFC Top 100 Direct (125497) plus the 5 schemes named in the Day 1
brief, parses the JSON and saves one raw CSV per scheme in data/raw/live/.
If the API cannot be reached, the script logs the error and keeps going.

    python scripts/live_nav_fetch.py
"""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "data" / "raw" / "live"
BASE_URL = "https://api.mfapi.in/mf/{code}"

SCHEMES = {
    125497: "HDFC Top 100 Direct",
    119551: "SBI Bluechip",
    120503: "ICICI Bluechip",
    118632: "Nippon Large Cap",
    119092: "Axis Bluechip",
    120841: "Kotak Bluechip",
}


def fetch_nav(code: int, retries: int = 3, timeout: int = 30) -> pd.DataFrame:
    """Download the NAV history for one scheme and return it as a DataFrame."""
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(BASE_URL.format(code=code), timeout=timeout)
            response.raise_for_status()
            payload = response.json()
            df = pd.DataFrame(payload["data"])
            df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")
            df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
            df.insert(0, "amfi_code", code)
            df.insert(1, "scheme_name", payload.get("meta", {}).get("scheme_name", SCHEMES[code]))
            return df.sort_values("date").reset_index(drop=True)
        except (requests.RequestException, KeyError, ValueError) as exc:
            last_error = exc
            print(f"  attempt {attempt}/{retries} failed for {code}: {exc}")
            time.sleep(2 * attempt)
    raise RuntimeError(f"Could not fetch {code}") from last_error


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ok, failed = [], []
    for code, label in SCHEMES.items():
        print(f"Fetching {code} ({label}) ...")
        try:
            df = fetch_nav(code)
        except RuntimeError as exc:
            print(f"  FAILED: {exc}")
            failed.append(code)
            continue
        path = OUT_DIR / f"nav_{code}.csv"
        df.to_csv(path, index=False)
        print(f"  saved {len(df)} rows ({df['date'].min().date()} to {df['date'].max().date()}) -> {path}")
        ok.append(code)
    print(f"\nDone. Success: {ok}  Failed: {failed}")


if __name__ == "__main__":
    main()
