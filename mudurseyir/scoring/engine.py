"""Ana Skorlama Motoru.

Tüm metrik kaynaklarını birleştirir, peer group bazlı percentile rank ile
normalize eder ve ağırlıklı toplam skor hesaplar.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Config'e erişim
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config.scoring_config import (
    CATEGORY_WEIGHTS,
    METRICS,
    PEER_GROUP_COLUMN,
    RISK_THRESHOLDS,
    SCORE_RANGE,
)
from mudurseyir.utils.normalize import clip_score, invert_score, percentile_rank, winsorize


# ---------------------------------------------------------------------------
# Metrik adı → hesaplanmış sütun adı eşleştirmesi
# ---------------------------------------------------------------------------
METRIC_COL_MAP = {
    # -- Portfolio Quality --
    "npl_ratio": "TAKIP_TOPLAM_KREDI_ORAN",
    "watchlist_npl_ratio": "YI_TAKIP_TOPLAM_KREDI_ORAN",
    "watchlist_ratio": "YI_ORANI",
    "npl_customer_ratio": "NPL_MUSTERI_ORANI",
    "yi_customer_ratio": "YI_MUSTERI_ORANI",
    "memzuc85_ratio": "MEMZUC85_TOPLAM_ORANI",
    # -- Concentration --
    "single_name_concentration": "HHI",
    "top5_concentration": "TOP5_CONCENTRATION",
    "customer_count_vs_benchmark": "BENCHMARK_MUSTERI_SAYISI",
    "city_mismatch_ratio": "CITY_MISMATCH_RATIO",
    "group_exposure_ratio": "GROUP_EXPOSURE_RATIO",
    # -- Collateral --
    "total_collateral_ratio": "TOPLAM_TA_ORANI",
    "collateral_ex_vehicle_ratio": "TASIT_HARIC_TA_ORANI",
    "yi_npl_collateral_ratio": "TASIT_HARIC_YI_TAKIP_TA_ORANI",
    "real_estate_share": "REAL_ESTATE_SHARE",
    "deposit_pledge_share": "DEPOSIT_PLEDGE_SHARE",
    # -- Early Warning --
    "yi_migration_trend": "YI_MIGRATION_SLOPE",
    "npl_migration_trend": "NPL_MIGRATION_SLOPE",
    "memzuc_deterioration": "ORT_MEMZUC",
    "memzuc85_yi_ratio": "MEMZUC85_YIT_ORANI",
    "stage_migration_rate": "STAGE_MIGRATION_RATE",  # ham veriden ileride
    "overdue_signal": "OVERDUE_SIGNAL_RATIO",
    # -- Underwriting Behaviour --
    "limit_growth_aggression": "LIMIT_GROWTH_MEDIAN",
    "our_share_vs_sector": "OUR_SHARE_VS_SECTOR",
    "authorization_breach_tendency": "AUTH_BREACH_RATIO",
    "bkm_turnover_alignment": "BKM_LIMIT_CORR",
    "new_vintage_quality": "NEW_VINTAGE_NPL_RATE",
    "transfer_in_deterioration": "TRANSFER_DETERIORATION",
    # -- Recovery --
    "recovery_ratio": "RECOVERY_RATIO",
    "current_year_recovery": "CY_RECOVERY_RATIO",
    "npl_balance_trend": "NPL_BALANCE_SLOPE",
}


def _score_metric_within_peer(
    series: pd.Series,
    peer_groups: pd.Series,
    direction: str,
) -> pd.Series:
    """Peer group içinde percentile rank hesaplar ve yönüne göre çevirir."""
    scored = pd.Series(np.nan, index=series.index)

    for group_name in peer_groups.unique():
        mask = peer_groups == group_name
        subset = series[mask]
        if subset.notna().sum() < 2:
            continue
        ranked = percentile_rank(winsorize(subset))
        scored[mask] = ranked

    if direction == "lower_better":
        scored = invert_score(scored)

    return clip_score(scored)


def merge_all_metrics(
    pivot_df: pd.DataFrame,
    raw_metrics_df: pd.DataFrame,
    daily_metrics_df: pd.DataFrame,
    manager_col: str = "KREDI_MUDURU",
) -> pd.DataFrame:
    """Tüm metrik kaynaklarını tek bir dataframe'de birleştirir."""
    merged = pivot_df.copy()

    if raw_metrics_df is not None and not raw_metrics_df.empty:
        merged = merged.merge(raw_metrics_df, on=manager_col, how="left")

    if daily_metrics_df is not None and not daily_metrics_df.empty:
        merged = merged.merge(daily_metrics_df, on=manager_col, how="left")

    return merged


def score_managers(
    merged_df: pd.DataFrame,
    manager_col: str = "KREDI_MUDURU",
) -> pd.DataFrame:
    """Ana skorlama fonksiyonu.

    Parameters
    ----------
    merged_df : pd.DataFrame
        merge_all_metrics çıktısı — tüm metrikler tek tabloda.

    Returns
    -------
    pd.DataFrame
        Her müdür için kategori skorları, toplam skor ve risk seviyesi.
    """
    result = merged_df[[manager_col]].copy()
    if PEER_GROUP_COLUMN in merged_df.columns:
        result[PEER_GROUP_COLUMN] = merged_df[PEER_GROUP_COLUMN]
        peer_groups = merged_df[PEER_GROUP_COLUMN]
    else:
        peer_groups = pd.Series("ALL", index=merged_df.index)

    category_scores = {}

    for category, metrics in METRICS.items():
        cat_score = pd.Series(0.0, index=merged_df.index)
        total_weight = 0.0

        for metric_key, metric_def in metrics.items():
            col = METRIC_COL_MAP.get(metric_key)
            if col is None or col not in merged_df.columns:
                continue

            raw_values = merged_df[col].astype(float)
            direction = metric_def["direction"]
            weight = metric_def["weight"]

            metric_score = _score_metric_within_peer(raw_values, peer_groups, direction)
            cat_score += metric_score.fillna(50.0) * weight  # NaN → nötr skor
            total_weight += weight

        if total_weight > 0:
            cat_score = cat_score / total_weight

        col_name = f"SKOR_{category.upper()}"
        result[col_name] = clip_score(cat_score)
        category_scores[category] = result[col_name]

    # -- Ağırlıklı toplam skor --
    result["TOPLAM_SKOR"] = sum(
        category_scores[cat] * CATEGORY_WEIGHTS[cat]
        for cat in CATEGORY_WEIGHTS
        if cat in category_scores
    )
    result["TOPLAM_SKOR"] = clip_score(result["TOPLAM_SKOR"])

    # -- Risk seviyesi --
    result["RISK_SEVIYESI"] = pd.cut(
        result["TOPLAM_SKOR"],
        bins=[
            -0.1,
            RISK_THRESHOLDS["critical"],
            RISK_THRESHOLDS["high_risk"],
            RISK_THRESHOLDS["moderate"],
            RISK_THRESHOLDS["acceptable"],
            100.1,
        ],
        labels=["KRİTİK", "YÜKSEK RİSK", "ORTA", "KABUL EDİLEBİLİR", "GÜÇLÜ"],
    )

    return result
