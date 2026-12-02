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

Prophet wins overall, but almost all of the gap is the middle block (late September into October). In the other two blocks the two models are level.

The baseline loses that block because it copies the same week from last year, and this shop's revenue grows year over year, so last year's week is always too low. Prophet fits a trend and doesn't have that problem.

The last block is the run-up to the holidays and both models are about 44% off there. Weekly revenue swings between roughly $3k and $11k depending on how the live shows went, and neither model knows when the shows are.

I wouldn't plan purchases off a 27% error. That's why the app draws the range around the forecast, and the range is the bit worth looking at.

All of this is synthetic data. It shows the method works. It doesn't show how it would do on a real shop.
