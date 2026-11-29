"""Tests for HoltForecaster and MovingAverageForecaster — key concept tests only."""

import pandas as pd
import pytest

from src.forecast import HoltForecaster, MovingAverageForecaster, make_forecaster


@pytest.fixture
def monthly():
    """24 months of synthetic basket counts with a mild downward trend."""
    idx = [f"2014-{m:02d}" for m in range(1, 13)] + [f"2015-{m:02d}" for m in range(1, 13)]
    vals = [800, 820, 790, 850, 900, 870, 840, 810, 780, 760, 730, 700,
            680, 660, 650, 640, 620, 610, 600, 590, 580, 570, 560, 550]
    return pd.Series(vals, index=idx)


# ── HoltForecaster ────────────────────────────────────────────────────────────

def test_holt_forecast_has_correct_horizon(monthly):
    """fit_predict(horizon=3) returns exactly 3 periods."""
    fc, lo, hi = HoltForecaster().fit_predict(monthly, 3)
    assert len(fc) == len(lo) == len(hi) == 3


def test_holt_forecast_index_follows_series(monthly):
    """Forecast index immediately follows the last training period."""
    fc, _, _ = HoltForecaster().fit_predict(monthly, 2)
    assert fc.index[0] == "2016-01"
    assert fc.index[1] == "2016-02"


def test_holt_confidence_interval_lo_le_hi(monthly):
    """Lower bound must never exceed upper bound."""
    _, lo, hi = HoltForecaster().fit_predict(monthly, 3)
    assert (lo.values <= hi.values).all()


def test_holt_forecast_values_non_negative(monthly):
    """Forecasts and bounds must be ≥ 0."""
    fc, lo, _ = HoltForecaster().fit_predict(monthly, 3)
    assert (fc.values >= 0).all()
    assert (lo.values >= 0).all()


# ── MovingAverageForecaster ───────────────────────────────────────────────────

def test_ma_forecast_is_flat(monthly):
    """Moving-average forecast is constant (mean of last window)."""
    fc, _, _ = MovingAverageForecaster(window=3).fit_predict(monthly, 4)
    assert len(fc) == 4
    assert abs(fc.iloc[0] - fc.iloc[-1]) < 1e-9


def test_ma_forecast_matches_window_mean(monthly):
    """The flat forecast equals the mean of the last 3 observations."""
    fc, _, _ = MovingAverageForecaster(window=3).fit_predict(monthly, 1)
    expected = float(monthly.iloc[-3:].mean())
    assert abs(fc.iloc[0] - expected) < 1e-6


# ── make_forecaster factory ───────────────────────────────────────────────────

def test_make_forecaster_holt():
    assert isinstance(make_forecaster("holt"), HoltForecaster)


def test_make_forecaster_moving_average():
    assert isinstance(make_forecaster("moving_average"), MovingAverageForecaster)


def test_make_forecaster_default_is_holt():
    assert isinstance(make_forecaster(), HoltForecaster)


# ── backtest_mape ─────────────────────────────────────────────────────────────

def test_backtest_mape_returns_non_negative_float(monthly):
    mape = HoltForecaster().backtest_mape(monthly)
    assert isinstance(mape, float)
    assert mape >= 0


def test_backtest_mape_too_short_returns_nan():
    short = pd.Series([100, 200, 300, 400, 500, 600], index=[f"2015-{m:02d}" for m in range(1, 7)])
    import math
    mape = HoltForecaster().backtest_mape(short, test_months=6)
    assert math.isnan(mape)
