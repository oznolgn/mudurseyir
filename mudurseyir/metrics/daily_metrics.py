"""Günlük (time-series) veriden trend/migrasyon metrikleri.

Pivot tabloda _GUNLUK sonekli sütunlar zaman serisi olarak
birden fazla satır (müdür x gün) şeklinde gelir.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def _ols_slope(y: pd.Series) -> float:
    """Basit OLS eğim hesaplama (trend)."""
    y_clean = y.dropna()
    if len(y_clean) < 3:
        return np.nan
    x = np.arange(len(y_clean))
    slope, _, _, _, _ = stats.linregress(x, y_clean.values)
    return slope


def compute_daily_trends(
    daily_df: pd.DataFrame,
    manager_col: str = "KREDI_MUDURU",
    date_col: str = "GUN_ARALIGI",
) -> pd.DataFrame:
    """Günlük veriden müdür bazlı trend metrikleri hesaplar.

    Parameters
    ----------
    daily_df : pd.DataFrame
        Müdür x gün bazında günlük metrik satırları.

    Returns
    -------
    pd.DataFrame
        Bir satır = bir müdür. Trend metrikleri.
    """
    results = []

    for manager_id, grp in daily_df.groupby(manager_col):
        grp = grp.sort_values(date_col)

        # Yakın izleme oranı trendi
        yi_ratio_daily = grp["YAKIN_IZLEME_RISK_GUNLUK"] / grp["TOPLAM_KREDI_GUNLUK"].replace(
            0, np.nan
        )
        yi_slope = _ols_slope(yi_ratio_daily)

        # NPL oranı trendi
        npl_ratio_daily = grp["TAKIP_BAKIYE_GUNLUK"] / grp["TOPLAM_KREDI_GUNLUK"].replace(
            0, np.nan
        )
        npl_slope = _ols_slope(npl_ratio_daily)

        # Takip bakiye trend (absolut)
        npl_balance_slope = _ols_slope(grp["TAKIP_BAKIYE_GUNLUK"])

        results.append(
            {
                manager_col: manager_id,
                "YI_MIGRATION_SLOPE": yi_slope,
                "NPL_MIGRATION_SLOPE": npl_slope,
                "NPL_BALANCE_SLOPE": npl_balance_slope,
            }
        )

    return pd.DataFrame(results)
