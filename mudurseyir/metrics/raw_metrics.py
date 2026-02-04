"""Ham (müşteri seviyesi) veriden müdür bazlı türetilen metrikler.

Bu modül, pivot tablodan hesaplanamayan metrikleri ham veriden
müdür bazında aggregate eder.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from mudurseyir.utils.normalize import safe_divide


def _hhi(risks: pd.Series) -> float:
    """Herfindahl-Hirschman indeksi hesapla (0-10000 arası)."""
    total = risks.sum()
    if total == 0:
        return 0.0
    shares = risks / total
    return float((shares**2).sum() * 10_000)


def _top_n_share(risks: pd.Series, n: int = 5) -> float:
    """En büyük n müşterinin toplam riskteki payı."""
    total = risks.sum()
    if total == 0:
        return 0.0
    top = risks.nlargest(n).sum()
    return top / total


def compute_raw_metrics_per_manager(
    raw_df: pd.DataFrame,
    manager_col: str = "KREDI_MUDURU",
) -> pd.DataFrame:
    """Ham müşteri verisinden müdür bazlı türetilmiş metrikleri hesaplar.

    Returns
    -------
    pd.DataFrame
        Bir satır = bir müdür. Sütunlar türetilmiş metrikler.
    """
    results = []

    for manager_id, grp in raw_df.groupby(manager_col):
        n_customers = len(grp)
        risk = grp["RISK"].fillna(0)
        total_risk = risk.sum()

        # -- Konsantrasyon --
        hhi = _hhi(risk)
        top5 = _top_n_share(risk, 5)

        # -- Şehir uyumu --
        city_mismatch = 0.0
        if "SEHIR_UYUMLU_MU" in grp.columns:
            city_mismatch = (grp["SEHIR_UYUMLU_MU"] == False).sum() / max(n_customers, 1)  # noqa: E712

        # -- Grup riski --
        grup_risk = grp["GRUP_RISK"].fillna(0).sum() if "GRUP_RISK" in grp.columns else 0.0
        group_ratio = grup_risk / total_risk if total_risk > 0 else 0.0

        # -- Teminat yapısı --
        wt_total = grp["WEIGHTED_TEMINAT_TP_TOPLAM"].fillna(0).sum()
        gayrimenkul_cols = [c for c in grp.columns if "GAYRIMENKUL" in c and "GRUP" not in c]
        gayrimenkul_sum = grp[gayrimenkul_cols].fillna(0).sum().sum() if gayrimenkul_cols else 0.0
        real_estate_share = gayrimenkul_sum / wt_total if wt_total > 0 else 0.0

        mevduat_cols = [c for c in grp.columns if "MEVDUAT BLOKESI" in c and "GRUP" not in c]
        mevduat_sum = grp[mevduat_cols].fillna(0).sum().sum() if mevduat_cols else 0.0
        deposit_share = mevduat_sum / wt_total if wt_total > 0 else 0.0

        # -- Underwriting davranışı --
        limit_growth = np.nan
        if "SON_2_YIL_MAX_LIMIT_ARTISI" in grp.columns:
            limit_growth = grp["SON_2_YIL_MAX_LIMIT_ARTISI"].median()

        auth_breach = 0.0
        if "SUBE_IKRAZ_LIMITI" in grp.columns:
            limit_col = grp["SUBE_IKRAZ_LIMITI"].fillna(np.inf)
            auth_breach = (risk > limit_col).sum() / max(n_customers, 1)

        bkm_limit_corr = np.nan
        if "BKM_CIRO_LAST_YEAR" in grp.columns and "FIRMA_LIMIT" in grp.columns:
            valid = grp[["BKM_CIRO_LAST_YEAR", "FIRMA_LIMIT"]].dropna()
            if len(valid) > 5:
                bkm_limit_corr = valid["BKM_CIRO_LAST_YEAR"].corr(valid["FIRMA_LIMIT"])

        # -- Vintage kalitesi (son 2 yıl) --
        new_vintage_npl = np.nan
        if "ILK_KREDI_TAHSIS_TRH" in grp.columns and "TAKIP_FLAG" in grp.columns:
            cutoff = pd.Timestamp.now() - pd.DateOffset(years=2)
            tahsis = pd.to_datetime(grp["ILK_KREDI_TAHSIS_TRH"], errors="coerce")
            new_vintage = grp[tahsis >= cutoff]
            if len(new_vintage) > 0:
                new_vintage_npl = new_vintage["TAKIP_FLAG"].sum() / len(new_vintage)

        # -- Devir sonrası bozulma --
        transfer_deterioration = np.nan
        if "DEVIR_MI" in grp.columns and "TAKIP_FLAG" in grp.columns:
            transfers = grp[grp["DEVIR_MI"] == True]  # noqa: E712
            if len(transfers) > 0:
                transfer_deterioration = transfers["TAKIP_FLAG"].sum() / len(transfers)

        # -- Tahsilat performansı --
        recovery_ratio = np.nan
        if "TAHSIL_EDILEN_ANAPARA" in grp.columns and "INTIKAL_TUTARI" in grp.columns:
            intikal = grp["INTIKAL_TUTARI"].fillna(0).sum()
            if intikal > 0:
                recovery_ratio = grp["TAHSIL_EDILEN_ANAPARA"].fillna(0).sum() / intikal

        cy_recovery = np.nan
        if "BUYIL_TAHSIL_EDILEN_ANAPARA" in grp.columns and "TAKIP_BAKIYE_TP" in grp.columns:
            takip_bal = grp["TAKIP_BAKIYE_TP"].fillna(0).sum()
            if takip_bal > 0:
                cy_recovery = grp["BUYIL_TAHSIL_EDILEN_ANAPARA"].fillna(0).sum() / takip_bal

        # -- Gecikme sinyali --
        overdue_signal = 0.0
        if "EN_YUKSEK_GEC_GUN_SAY" in grp.columns:
            overdue_signal = (grp["EN_YUKSEK_GEC_GUN_SAY"].fillna(0) > 30).sum() / max(
                n_customers, 1
            )

        # -- Sektör vs banka limit büyümesi --
        our_share_vs_sector = np.nan
        banka_cols = [c for c in grp.columns if "BANKAMIZ_LIMIT" in c]
        sektor_cols = [c for c in grp.columns if "BANKACILIK_LIMIT" in c]
        if banka_cols and sektor_cols:
            # Basit yaklaşım: son/ilk dönem oranı
            pass  # ileride detaylandırılacak, veri formatına göre

        results.append(
            {
                manager_col: manager_id,
                "HHI": hhi,
                "TOP5_CONCENTRATION": top5,
                "CITY_MISMATCH_RATIO": city_mismatch,
                "GROUP_EXPOSURE_RATIO": group_ratio,
                "REAL_ESTATE_SHARE": real_estate_share,
                "DEPOSIT_PLEDGE_SHARE": deposit_share,
                "LIMIT_GROWTH_MEDIAN": limit_growth,
                "AUTH_BREACH_RATIO": auth_breach,
                "BKM_LIMIT_CORR": bkm_limit_corr,
                "NEW_VINTAGE_NPL_RATE": new_vintage_npl,
                "TRANSFER_DETERIORATION": transfer_deterioration,
                "RECOVERY_RATIO": recovery_ratio,
                "CY_RECOVERY_RATIO": cy_recovery,
                "OVERDUE_SIGNAL_RATIO": overdue_signal,
            }
        )

    return pd.DataFrame(results)
