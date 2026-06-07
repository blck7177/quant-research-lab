from __future__ import annotations

import argparse
import json
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True, choices=["yfinance"])
    parser.add_argument("--tickers", required=True, help="Comma-separated tickers.")
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--out", default="data/processed/prices.parquet")
    parser.add_argument("--manifest", default=None)
    args = parser.parse_args()

    tickers = [x.strip().upper() for x in args.tickers.split(",") if x.strip()]

    if args.provider == "yfinance":
        try:
            import yfinance as yf
        except Exception as e:
            return {
                "status": "error",
                "error_type": "missing_dependency",
                "message": "yfinance is not installed.",
                "debug_hint": "Install yfinance in the quant lab environment.",
                "exception": repr(e),
            }

        raw = yf.download(
            tickers,
            start=args.start,
            end=args.end,
            auto_adjust=True,
            progress=False,
        )

        if isinstance(raw.columns, pd.MultiIndex):
            level0 = raw.columns.get_level_values(0).unique().tolist()
            if "Close" in level0:
                prices = raw["Close"]
            elif "Adj Close" in level0:
                prices = raw["Adj Close"]
            else:
                return {
                    "status": "error",
                    "error_type": "data_error",
                    "message": f"Could not find Close or Adj Close in yfinance columns: {list(raw.columns)}",
                    "debug_hint": "Check yfinance version or ticker list.",
                }
        else:
            # Single ticker - raw has flat columns like Open/High/Low/Close/Volume
            if "Close" in raw.columns:
                prices = raw[["Close"]].rename(columns={"Close": tickers[0]})
            else:
                return {
                    "status": "error",
                    "error_type": "data_error",
                    "message": f"Unexpected columns from yfinance single-ticker download: {list(raw.columns)}",
                    "debug_hint": "Check yfinance version compatibility.",
                }

        prices = prices.dropna(how="all").ffill()

        if prices.empty:
            return {
                "status": "error",
                "error_type": "data_error",
                "message": "No data returned from yfinance for given tickers and date range.",
                "debug_hint": "Verify tickers and date range are valid.",
            }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prices.to_parquet(out_path)

    returns_path = out_path.parent / "returns.parquet"
    prices.pct_change().dropna(how="all").to_parquet(returns_path)

    dataset_id = (
        f"{args.provider}_{'_'.join(tickers)}_{args.start}_{args.end}".replace("-", "")
    )
    manifest_path = (
        Path(args.manifest)
        if args.manifest
        else Path("data/manifests") / f"{dataset_id}.json"
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    manifest = {
        "dataset_id": dataset_id,
        "source": args.provider,
        "download_timestamp": now_iso(),
        "tickers": tickers,
        "fields": ["close"],
        "frequency": "daily",
        "adjustment_method": "auto_adjust=True",
        "start_date": args.start,
        "end_date": args.end,
        "missing_data_treatment": "drop all-empty rows, forward-fill remaining missing prices",
        "survivorship_risk_note": "Ticker list is user/agent selected and may contain survivorship bias.",
        "license_usage_note": "Public data source. Verify provider terms before production use.",
        "output_prices": str(out_path),
        "output_returns": str(returns_path),
    }

    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    return {
        "status": "success",
        "provider": args.provider,
        "tickers": tickers,
        "prices": str(out_path),
        "returns": str(returns_path),
        "manifest": str(manifest_path),
        "rows": int(len(prices)),
    }


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2, sort_keys=True))
    except Exception as e:
        import traceback
        print(json.dumps({
            "status": "error",
            "error_type": "unhandled_exception",
            "message": str(e),
            "traceback": traceback.format_exc(),
            "debug_hint": "Inspect qrlab_collect arguments and provider output.",
        }, indent=2, sort_keys=True))
