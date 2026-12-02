# Forecast backtest

Data: synthetic sample (`sample_data/sample_orders.csv`), 151 full weeks of net revenue (2024-01-01 to 2026-11-16).

Method: rolling origin. The last 12 weeks are held out and forecast in 3 blocks of 4 weeks. Each block is forecast by a model trained only on the weeks before it.

Reproduce: `python scripts/backtest.py`

| Model | MAPE | MAE |
|---|---|---|
| Seasonal naive | 37.1% | $1,904 |
| Prophet | 27.1% | $1,370 |

Per block (MAPE):

| Block starting | Seasonal naive | Prophet |
|---|---|---|
| 2026-08-31 | 23.1% | 23.6% |
| 2026-09-28 | 43.9% | 12.8% |
| 2026-10-26 | 44.2% | 44.9% |

**Lower error: Prophet.**

## Notes

- Prophet wins overall, and almost all of the gap comes from one block (late September into October). In the other
  two blocks the models are level.
- The seasonal-naive baseline copies the same week from last year. This shop's revenue grows year over year, so last
  year's week is too low every time. Prophet fits a trend and doesn't have that problem.
- Both models are about 44% off in the last block, which covers the run-up to the holidays. Weekly revenue there
  swings between about $3k and $11k depending on how the live shows went, and neither model knows the show schedule.
- A 27% error is too large to plan purchases on. The forecast is shown with its range for that reason, and the range
  is the part worth reading.
- These numbers are from synthetic data. They show the method works, not how well it would do on a real shop.
