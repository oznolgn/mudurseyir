"""Skor normalizasyon yardımcıları."""

from __future__ import annotations

import numpy as np
import pandas as pd


def percentile_rank(series: pd.Series) -> pd.Series:
    """Her değeri peer group içindeki yüzdelik dilimine çevirir (0-100).

    NaN değerler NaN olarak kalır.
    """
    return series.rank(pct=True, na_option="keep") * 100


def invert_score(score: pd.Series) -> pd.Series:
    """lower_better metrikler için skoru tersine çevirir: 100 - score."""
    return 100.0 - score


def clip_score(score: pd.Series, low: float = 0.0, high: float = 100.0) -> pd.Series:
    return score.clip(lower=low, upper=high)


def winsorize(series: pd.Series, lower_pct: float = 0.01, upper_pct: float = 0.99) -> pd.Series:
    """Aşırı uç değerleri belirli percentile'lara kırpar."""
    low = series.quantile(lower_pct)
    high = series.quantile(upper_pct)
    return series.clip(lower=low, upper=high)


def safe_divide(numerator: pd.Series, denominator: pd.Series, fill: float = 0.0) -> pd.Series:
    """Sıfıra bölme güvenli oran hesaplama."""
    result = numerator / denominator.replace(0, np.nan)
    return result.fillna(fill)
