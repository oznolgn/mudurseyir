"""Uçtan uca skorlama pipeline.

Kullanım:
    from mudurseyir.pipeline import run_pipeline

    results = run_pipeline(
        pivot_df=pivot_dataframe,
        raw_df=raw_dataframe,       # opsiyonel
        daily_df=daily_dataframe,    # opsiyonel
    )
"""

from __future__ import annotations

import pandas as pd

from mudurseyir.metrics.daily_metrics import compute_daily_trends
from mudurseyir.metrics.pivot_metrics import compute_pivot_metrics
from mudurseyir.metrics.raw_metrics import compute_raw_metrics_per_manager
from mudurseyir.profiling.profiler import assign_profiles, generate_action_report
from mudurseyir.scoring.engine import merge_all_metrics, score_managers


def run_pipeline(
    pivot_df: pd.DataFrame,
    raw_df: pd.DataFrame | None = None,
    daily_df: pd.DataFrame | None = None,
    manager_col: str = "KREDI_MUDURU",
) -> dict:
    """Tam skorlama pipeline'ını çalıştırır.

    Parameters
    ----------
    pivot_df : pd.DataFrame
        Müdür bazlı aggrege edilmiş pivot tablo.
    raw_df : pd.DataFrame, optional
        Müşteri bazlı ham veri — konsantrasyon, teminat yapısı vb. için.
    daily_df : pd.DataFrame, optional
        Müdür x gün bazlı günlük metrikler — trend analizi için.

    Returns
    -------
    dict
        "scored_df"    : pd.DataFrame — tüm skorlar
        "profiled_df"  : pd.DataFrame — profil tipleri atanmış
        "action_report": list[dict]   — müdür bazlı aksiyon önerileri
        "summary"      : dict         — özet istatistikler
    """
    # 1. Pivot metrik türetmeleri
    pivot_enriched = compute_pivot_metrics(pivot_df)

    # 2. Ham veriden müdür bazlı metrikler
    raw_metrics = pd.DataFrame()
    if raw_df is not None and not raw_df.empty:
        raw_metrics = compute_raw_metrics_per_manager(raw_df, manager_col)

    # 3. Günlük trend metrikleri
    daily_metrics = pd.DataFrame()
    if daily_df is not None and not daily_df.empty:
        daily_metrics = compute_daily_trends(daily_df, manager_col)

    # 4. Birleştir
    merged = merge_all_metrics(pivot_enriched, raw_metrics, daily_metrics, manager_col)

    # 5. Skorla
    scored = score_managers(merged, manager_col)

    # 6. Profille
    profiled = assign_profiles(scored)

    # 7. Aksiyon raporu
    actions = generate_action_report(profiled, manager_col)

    # 8. Özet
    summary = {
        "total_managers": len(profiled),
        "risk_distribution": profiled["RISK_SEVIYESI"].value_counts().to_dict(),
        "profile_distribution": profiled["BIRINCIL_PROFIL"].value_counts().to_dict(),
        "avg_score": round(profiled["TOPLAM_SKOR"].mean(), 1),
        "critical_count": int((profiled["RISK_SEVIYESI"] == "KRİTİK").sum()),
        "high_risk_count": int((profiled["RISK_SEVIYESI"] == "YÜKSEK RİSK").sum()),
    }

    return {
        "scored_df": scored,
        "profiled_df": profiled,
        "action_report": actions,
        "summary": summary,
    }
