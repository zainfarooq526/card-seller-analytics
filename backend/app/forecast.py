"""Weekly net revenue forecast.

Two models with the same inputs and outputs so the backtest can compare them:
  baseline_forecast  seasonal naive (same week last year, or the last 4-week average)
  prophet_forecast   Prophet, only if it is installed
"""

import statistics
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import current_user
from app.config import get_settings
from app.dashboard import weekly_net
from app.db import User, get_db

router = APIRouter(prefix="/api/forecast", tags=["forecast"])

HORIZON_WEEKS = 8
YEAR = 52


def fill_weeks(rows: list[dict]) -> list[tuple[date, float]]:
    """Turn the SQL rows into one value per week with zeros for weeks without sales."""
    if not rows:
        return []
    values = {date.fromisoformat(r["week"]): r["net_revenue"] for r in rows}
    week, last = min(values), max(values)
    series = []
    while week <= last:
        series.append((week, values.get(week, 0.0)))
        week += timedelta(weeks=1)
    return series


def naive_value(history: list[float], steps_ahead: int) -> float:
    index = len(history) + steps_ahead - 1 - YEAR
    if 0 <= index < len(history):
        return history[index]
    recent = history[-4:]
    return sum(recent) / len(recent)


def baseline_forecast(history: list[float], horizon: int = HORIZON_WEEKS) -> list[dict]:
    if not history:
        return []
    # spread of the band = how wrong this same method was on the weeks we already know
    errors = [history[i] - naive_value(history[:i], 1) for i in range(max(4, len(history) - 26), len(history))]
    spread = 1.28 * statistics.pstdev(errors) if len(errors) > 1 else 0.0
    out = []
    for step in range(1, horizon + 1):
        value = naive_value(history, step)
        out.append({"value": round(value, 2), "low": round(max(value - spread, 0), 2),
                    "high": round(value + spread, 2)})
    return out


def prophet_forecast(weeks: list[date], history: list[float], horizon: int = HORIZON_WEEKS) -> list[dict]:
    import logging

    import pandas as pd
    from prophet import Prophet

    logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
    model = Prophet(weekly_seasonality=False, daily_seasonality=False, yearly_seasonality=len(history) >= 2 * YEAR,
                    interval_width=0.8)
    model.fit(pd.DataFrame({"ds": pd.to_datetime(weeks), "y": history}))
    future = model.make_future_dataframe(periods=horizon, freq="W-MON", include_history=False)
    result = model.predict(future)
    return [{"value": round(max(r.yhat, 0), 2), "low": round(max(r.yhat_lower, 0), 2),
             "high": round(max(r.yhat_upper, 0), 2)} for r in result.itertuples()]


@router.get("")
def forecast(user: User = Depends(current_user), db: Session = Depends(get_db)):
    series = fill_weeks(weekly_net(db, user))
    # the week of the most recent sale is probably not finished yet, so leave it out
    series = series[:-1]
    if len(series) < 8:
        return {"model": None, "weeks": [], "reason": "Need at least 8 full weeks of sales to forecast"}

    weeks, history = [w for w, _ in series], [v for _, v in series]
    model = get_settings().forecast_model
    points = None
    if model == "prophet":
        try:
            points = prophet_forecast(weeks, history)
        except Exception:
            model = "baseline"
    if points is None:
        points = baseline_forecast(history)
    return {
        "model": model,
        "weeks": [{"week": (weeks[-1] + timedelta(weeks=i + 1)).isoformat(), **p} for i, p in enumerate(points)],
    }
