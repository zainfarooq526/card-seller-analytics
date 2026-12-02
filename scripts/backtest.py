"""Compare Prophet with the seasonal-naive baseline on weekly net revenue.

Rolling origin: hold out the last 12 weeks and forecast them in three 4-week blocks, each time training
only on the weeks before the block.

    pip install -r backend/requirements-forecast.txt
    python scripts/backtest.py                      (sample data)
    python scripts/backtest.py path/to/orders.csv   (your own export, same columns)

Writes docs/forecast-backtest.md.
"""

import csv
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.forecast import baseline_forecast, prophet_forecast  # noqa: E402

HOLDOUT, STEP = 12, 4


def weekly_series(path: Path):
    totals = defaultdict(float)
    with path.open() as f:
        for row in csv.DictReader(f):
            day = datetime.fromisoformat(row["sold_at"]).date()
            week = day - timedelta(days=day.weekday())
            totals[week] += float(row["sale_price"]) - float(row["platform_fee"]) - float(row["shipping_cost"])
    weeks = sorted(totals)[:-1]  # the last week is partial
    return weeks, [totals[w] for w in weeks]


def score(actual, predicted):
    errors = [abs(a - p) for a, p in zip(actual, predicted, strict=True)]
    mape = sum(e / a for e, a in zip(errors, actual, strict=True) if a) / len(actual) * 100
    return mape, sum(errors) / len(errors)


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "sample_data" / "sample_orders.csv"
    weeks, values = weekly_series(path)
    n = len(values)

    predictions = {"Seasonal naive": [], "Prophet": []}
    folds = []
    for start in range(n - HOLDOUT, n, STEP):
        train_w, train_v = weeks[:start], values[:start]
        actual = values[start:start + STEP]
        naive = [p["value"] for p in baseline_forecast(train_v, STEP)]
        prophet = [p["value"] for p in prophet_forecast(train_w, train_v, STEP)]
        predictions["Seasonal naive"] += naive
        predictions["Prophet"] += prophet
        folds.append((weeks[start], score(actual, naive), score(actual, prophet)))

    actual = values[n - HOLDOUT:]
    results = {name: score(actual, preds) for name, preds in predictions.items()}
    winner = min(results, key=lambda name: results[name][0])

    is_sample = path.parent.name == "sample_data"
    lines = [
        "# Forecast backtest",
        "",
        f"Data: {'synthetic sample (`sample_data/sample_orders.csv`)' if is_sample else 'private export'}, "
        f"{n} full weeks of net revenue ({weeks[0]} to {weeks[-1]}).",
        "",
        f"Method: rolling origin. The last {HOLDOUT} weeks are held out and forecast in {HOLDOUT // STEP} blocks of "
        f"{STEP} weeks. Each block is forecast by a model trained only on the weeks before it.",
        "",
        "Reproduce: `python scripts/backtest.py`",
        "",
        "| Model | MAPE | MAE |",
        "|---|---|---|",
    ]
    lines += [f"| {name} | {mape:.1f}% | ${mae:,.0f} |" for name, (mape, mae) in results.items()]
    lines += ["", "Per block (MAPE):", "", "| Block starting | Seasonal naive | Prophet |", "|---|---|---|"]
    lines += [f"| {week} | {naive[0]:.1f}% | {prophet[0]:.1f}% |" for week, naive, prophet in folds]
    lines += ["", f"**Lower error: {winner}.**", ""]
    out = ROOT / "docs" / "forecast-backtest.md"
    notes = out.read_text().split("## Notes", 1)[1] if out.exists() and "## Notes" in out.read_text() else None
    if notes:
        lines += ["## Notes" + notes.rstrip()]
    out.write_text("\n".join(lines) + "\n")
    for name, (mape, mae) in results.items():
        print(f"{name}: MAPE {mape:.1f}%, MAE ${mae:,.0f}")


if __name__ == "__main__":
    main()
