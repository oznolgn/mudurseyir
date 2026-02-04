"""Müdür Profilleme ve Aksiyon Öneri Modülü.

Skora ek olarak, her müdürün davranış örüntüsünü analiz eder ve
profil tipi atar. Her profil tipi için spesifik aksiyon önerileri üretir.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config.scoring_config import PROFILE_TYPES


# ---------------------------------------------------------------------------
# Profil tipi atama kuralları
# ---------------------------------------------------------------------------

# Her kategori skoru 40 altında ise "zayıf" kabul edilir
WEAK_THRESHOLD = 40.0
# Her kategori skoru 70 üstü ise "güçlü" kabul edilir
STRONG_THRESHOLD = 70.0


def _is_weak(score: float) -> bool:
    return score < WEAK_THRESHOLD


def _is_strong(score: float) -> bool:
    return score >= STRONG_THRESHOLD


def assign_profiles(scored_df: pd.DataFrame) -> pd.DataFrame:
    """Her müdüre bir veya daha fazla profil tipi atar.

    Parameters
    ----------
    scored_df : pd.DataFrame
        score_managers() çıktısı — kategori skorları ve toplam skor.

    Returns
    -------
    pd.DataFrame
        Eklenen sütunlar: PROFIL_TIPLERI (list), BIRINCIL_PROFIL (str)
    """
    cat_score_cols = {
        "portfolio_quality": "SKOR_PORTFOLIO_QUALITY",
        "concentration_structure": "SKOR_CONCENTRATION_STRUCTURE",
        "collateral_adequacy": "SKOR_COLLATERAL_ADEQUACY",
        "early_warning_migration": "SKOR_EARLY_WARNING_MIGRATION",
        "underwriting_behaviour": "SKOR_UNDERWRITING_BEHAVIOUR",
        "recovery_performance": "SKOR_RECOVERY_PERFORMANCE",
    }

    profile_list = []
    primary_profile = []

    for idx, row in scored_df.iterrows():
        profiles = []
        scores_for_profile = {}

        for profile_key, profile_def in PROFILE_TYPES.items():
            trigger_cats = profile_def["trigger_categories"]
            trigger_dir = profile_def["trigger_direction"]

            if trigger_dir == "all_strong":
                # Tüm kategoriler güçlü mü?
                all_strong = all(
                    _is_strong(row.get(cat_score_cols.get(cat, ""), 50))
                    for cat in cat_score_cols
                )
                if all_strong:
                    profiles.append(profile_key)
                    scores_for_profile[profile_key] = row.get("TOPLAM_SKOR", 0)
                continue

            if trigger_dir == "both_weak":
                # İlgili kategorilerin hepsi zayıf mı?
                all_weak = all(
                    _is_weak(row.get(cat_score_cols.get(cat, ""), 50))
                    for cat in trigger_cats
                )
                if all_weak:
                    profiles.append(profile_key)
                    worst = min(
                        row.get(cat_score_cols.get(cat, ""), 50) for cat in trigger_cats
                    )
                    scores_for_profile[profile_key] = worst
                continue

            if trigger_dir == "weak":
                # İlgili kategorilerden herhangi biri zayıf mı?
                for cat in trigger_cats:
                    score = row.get(cat_score_cols.get(cat, ""), 50)
                    if _is_weak(score):
                        profiles.append(profile_key)
                        scores_for_profile[profile_key] = score
                        break

        if not profiles:
            profiles.append("unclassified")
            scores_for_profile["unclassified"] = row.get("TOPLAM_SKOR", 50)

        profile_list.append(profiles)
        # Birincil profil = en düşük skorlu profil (en acil)
        primary = min(scores_for_profile, key=scores_for_profile.get)
        primary_profile.append(primary)

    result = scored_df.copy()
    result["PROFIL_TIPLERI"] = profile_list
    result["BIRINCIL_PROFIL"] = primary_profile
    return result


# ---------------------------------------------------------------------------
# Aksiyon önerileri
# ---------------------------------------------------------------------------

ACTION_RECOMMENDATIONS = {
    "risk_accumulator": [
        "Portföydeki Yİ ve takipteki müşterilerin detaylı dosya incelemesi yapılmalı.",
        "Tahsilat planı oluşturulmalı, takipteki müşteriler için hukuki süreç hızlandırılmalı.",
        "Yeni kredi tahsisi geçici olarak durdurulmalı veya üst onay şartına bağlanmalı.",
        "Müdürün kredi değerlendirme süreçleri denetlenmeli.",
    ],
    "concentrated_lender": [
        "Portföy çeşitlendirme planı hazırlanmalı.",
        "En büyük 5 müşterinin detaylı risk analizi yapılmalı.",
        "Tek isim limitleri gözden geçirilmeli.",
        "Yeni müşteri kazanım hedefi konulmalı.",
    ],
    "undercollateralized": [
        "Teminatsız veya düşük teminatlı müşterilerin listesi çıkarılmalı.",
        "Ek teminat talep süreçleri başlatılmalı.",
        "Teminat değerleme güncellemesi yapılmalı.",
        "Taşıt rehni dışında kaliteli teminat artırımı hedeflenmeli.",
    ],
    "aggressive_originator": [
        "Son dönem limit artışları tek tek incelenmeli.",
        "BKM cirosu ile limit tutarsızlığı olan müşteriler raporlanmalı.",
        "Yetki limiti aşımları için açıklama istenilmeli.",
        "Son 2 yılda kullandırılan kredilerin vintage analizi yapılmalı.",
    ],
    "deterioration_signal": [
        "Yakın izlemeye yeni düşen müşteriler acil değerlendirilmeli.",
        "MEMZUC bozulması olan müşterilerde erken uyarı aksiyonları alınmalı.",
        "Stage geçişleri haftalık takip edilmeli.",
        "30+ gün gecikmesi olan müşteriler için tahsilat planı oluşturulmalı.",
    ],
    "strong_performer": [
        "Başarılı uygulamalar diğer müdürlerle paylaşılmalı.",
        "Portföy büyüme kapasitesi değerlendirilmeli.",
    ],
    "unclassified": [
        "Genel portföy gözden geçirmesi yapılmalı.",
    ],
}


def generate_action_report(profiled_df: pd.DataFrame, manager_col: str = "KREDI_MUDURU") -> list[dict]:
    """Her müdür için aksiyon önerisi raporu üretir.

    Returns
    -------
    list[dict]
        Her dict: manager_id, profiles, risk_level, total_score, actions
    """
    reports = []

    for _, row in profiled_df.iterrows():
        profiles = row.get("PROFIL_TIPLERI", ["unclassified"])
        primary = row.get("BIRINCIL_PROFIL", "unclassified")

        all_actions = []
        for profile in profiles:
            label = PROFILE_TYPES.get(profile, {}).get("label", profile)
            actions = ACTION_RECOMMENDATIONS.get(profile, [])
            all_actions.append({"profile": label, "actions": actions})

        reports.append(
            {
                "manager_id": row[manager_col],
                "total_score": round(row.get("TOPLAM_SKOR", 0), 1),
                "risk_level": row.get("RISK_SEVIYESI", "BİLİNMİYOR"),
                "primary_profile": PROFILE_TYPES.get(primary, {}).get("label", primary),
                "all_profiles": [
                    PROFILE_TYPES.get(p, {}).get("label", p) for p in profiles
                ],
                "action_plans": all_actions,
            }
        )

    return reports
