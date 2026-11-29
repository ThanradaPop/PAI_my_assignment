"""Forecasters: Holt linear trend and moving-average baseline."""

import warnings
from abc import ABC, abstractmethod

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import Holt as _Holt  # import at module level for pre-warming


class Forecaster(ABC):
    """Abstract base. Each subclass implements fit_predict."""

    @abstractmethod
    def fit_predict(
        self, series: pd.Series, horizon: int
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        """
        Returns (forecast, lower_80, upper_80) as pd.Series with period strings as index.
        series: monthly basket counts indexed by 'YYYY-MM' strings.
        """

    def backtest_mape(self, series: pd.Series, test_months: int = 6) -> float:
        """Hold-out back-test on the last test_months. Returns MAPE (%)."""
        if len(series) <= test_months:
            return float("nan")
        train = series.iloc[:-test_months]
        actual = series.iloc[-test_months:].values.astype(float)
        forecast, _, _ = self.fit_predict(train, test_months)
        fc = forecast.values.astype(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            errors = np.where(actual != 0, np.abs(actual - fc) / actual, 0.0)
        return float(np.mean(errors) * 100)


class HoltForecaster(Forecaster):
    """
    Double exponential smoothing (Holt linear trend) via statsmodels.
    Appropriate for the 2015 downward trend observed in the dataset.
    """

    def fit_predict(
        self, series: pd.Series, horizon: int
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = _Holt(
                series.values.astype(float),
                exponential=False,
                initialization_method="estimated",
            ).fit(optimized=True)

        fc = np.maximum(model.forecast(horizon), 0.0)
        sigma = float(np.std(model.resid)) if len(model.resid) > 1 else float(np.mean(fc)) * 0.1
        z = 1.282  # 80% coverage
        future_idx = _next_periods(str(series.index[-1]), horizon)
        lower = pd.Series(np.maximum(fc - z * sigma, 0.0), index=future_idx)
        upper = pd.Series(fc + z * sigma, index=future_idx)
        return pd.Series(fc, index=future_idx), lower, upper


class MovingAverageForecaster(Forecaster):
    """3-month moving-average baseline (flat forecast)."""

    def __init__(self, window: int = 3) -> None:
        self._window = window

    def fit_predict(
        self, series: pd.Series, horizon: int
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        tail = series.iloc[-self._window :].astype(float)
        base = float(tail.mean())
        sigma = float(tail.std()) if len(tail) > 1 else base * 0.1
        z = 1.282
        fc = np.full(horizon, base)
        future_idx = _next_periods(str(series.index[-1]), horizon)
        lower = pd.Series(np.maximum(fc - z * sigma, 0.0), index=future_idx)
        upper = pd.Series(fc + z * sigma, index=future_idx)
        return pd.Series(fc, index=future_idx), lower, upper


def make_forecaster(method: str = "holt") -> Forecaster:
    """Factory: 'holt' or 'moving_average'."""
    if method == "moving_average":
        return MovingAverageForecaster()
    return HoltForecaster()


# ── helper ──────────────────────────────────────────────────────────────────

def _next_periods(last: str, n: int) -> list[str]:
    """Generate n 'YYYY-MM' strings after last."""
    dt = pd.Period(last, freq="M")
    return [(dt + i + 1).strftime("%Y-%m") for i in range(n)]
