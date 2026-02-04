"""
Kredi Müdürü Skorlama Modeli Konfigürasyonu
=============================================

6 Ana Kategori — her biri bağımsız profilleme ekseni olarak da kullanılır.
Toplam ağırlık = 1.0

"Agresif satış" yerine davranışsal göstergeleri ayrıştırıyoruz:
  - Portföy kalitesi          → sonuç odaklı (bozulma var mı?)
  - Konsantrasyon & yapı      → portföy sağlığı
  - Teminat yeterliliği       → geri kazanım gücü
  - Erken uyarı & migrasyon   → bozulma sinyalleri
  - Underwriting davranışı    → kredi verme tarzı (eski "agresif satış" burada eriyor)
  - Tahsilat & geri kazanım   → sorun yönetme becerisi
"""

# ---------------------------------------------------------------------------
# Kategori ağırlıkları
# ---------------------------------------------------------------------------
CATEGORY_WEIGHTS = {
    "portfolio_quality": 0.25,
    "concentration_structure": 0.15,
    "collateral_adequacy": 0.15,
    "early_warning_migration": 0.20,
    "underwriting_behaviour": 0.15,
    "recovery_performance": 0.10,
}

CATEGORY_LABELS_TR = {
    "portfolio_quality": "Portföy Kalitesi",
    "concentration_structure": "Konsantrasyon ve Yapı",
    "collateral_adequacy": "Teminat Yeterliliği",
    "early_warning_migration": "Erken Uyarı ve Migrasyon",
    "underwriting_behaviour": "Kredi Tahsis Davranışı",
    "recovery_performance": "Tahsilat ve Geri Kazanım",
}

# ---------------------------------------------------------------------------
# Her kategori altındaki metrikler
#   weight : kategori içi ağırlık (her kategoride toplamı 1.0)
#   source : "pivot" → müdür seviyesinde hazır  /  "derived" → ham veriden türetilecek
#   direction : "lower_better" veya "higher_better"
#   col / formula : pivot sütun adı veya türetme fonksiyonu referansı
# ---------------------------------------------------------------------------

METRICS = {
    # =======================================================================
    # 1. PORTFÖY KALİTESİ
    # =======================================================================
    "portfolio_quality": {
        "npl_ratio": {
            "label": "Takipteki Kredi Oranı (NPL Ratio)",
            "weight": 0.25,
            "source": "pivot",
            "col": "TAKIP_TOPLAM_KREDI_ORAN",
            "direction": "lower_better",
            "description": "Takip bakiyesi / Toplam kredi. Temel kredi kalitesi ölçüsü.",
        },
        "watchlist_npl_ratio": {
            "label": "Yİ + Takip / Toplam Kredi Oranı",
            "weight": 0.20,
            "source": "pivot",
            "col": "YI_TAKIP_TOPLAM_KREDI_ORAN",
            "direction": "lower_better",
            "description": "Yakın izleme ve takibin toplam krediye oranı.",
        },
        "watchlist_ratio": {
            "label": "Yakın İzleme Oranı",
            "weight": 0.15,
            "source": "pivot",
            "col": "YI_ORANI",
            "direction": "lower_better",
            "description": "Sadece yakın izleme riski / toplam kredi.",
        },
        "npl_customer_ratio": {
            "label": "Takipteki Müşteri Oranı",
            "weight": 0.15,
            "source": "derived",
            "formula": "TAKIP_MUSTERI_ADEDI / TOPLAM_MUSTERI_ADEDI",
            "direction": "lower_better",
            "description": "Adet bazında bozulma — tek büyük müşteri etkisini filtreler.",
        },
        "yi_customer_ratio": {
            "label": "Yİ Müşteri Oranı",
            "weight": 0.10,
            "source": "derived",
            "formula": "YI_MUSTERI_ADEDI / TOPLAM_MUSTERI_ADEDI",
            "direction": "lower_better",
            "description": "Yakın izlemeye düşen müşteri sayısı / toplam müşteri.",
        },
        "memzuc85_ratio": {
            "label": "MEMZUC ≥ 85 Müşteri Oranı",
            "weight": 0.15,
            "source": "derived",
            "formula": "MEMZUC85_TOPLAM / TOPLAM_MUSTERI_ADEDI",
            "direction": "lower_better",
            "description": "Yüksek MEMZUC payı müşteri yoğunluğu — sektördeki banka payı riski.",
        },
    },

    # =======================================================================
    # 2. KONSANTRASYON ve YAPI
    # =======================================================================
    "concentration_structure": {
        "single_name_concentration": {
            "label": "Tek İsim Konsantrasyonu (HHI)",
            "weight": 0.30,
            "source": "derived_raw",
            "formula": "hhi(customer_risk / total_risk)",
            "direction": "lower_better",
            "description": "Herfindahl-Hirschman indeksi — portföy dağılımı. "
                           "Yüksek HHI = az müşteriye bağımlılık.",
        },
        "top5_concentration": {
            "label": "En Büyük 5 Müşteri Payı",
            "weight": 0.20,
            "source": "derived_raw",
            "formula": "sum(top5_risk) / total_risk",
            "direction": "lower_better",
            "description": "İlk 5 müşterinin toplam riskteki payı.",
        },
        "customer_count_vs_benchmark": {
            "label": "Müşteri Sayısı / Benchmark",
            "weight": 0.15,
            "source": "pivot",
            "col": "BENCHMARK_MUSTERI_SAYISI",
            "direction": "higher_better",
            "description": "Müdürün portföy büyüklüğü kademedeki benchmark'a göre.",
        },
        "city_mismatch_ratio": {
            "label": "Şehir Uyumsuzluk Oranı",
            "weight": 0.20,
            "source": "derived_raw",
            "formula": "count(SEHIR_UYUMLU_MU == False) / total_customers",
            "direction": "lower_better",
            "description": "Şube ilinin dışından müşteri oranı — uzak müşteriyi tanıma riski.",
        },
        "group_exposure_ratio": {
            "label": "Grup Riski / Toplam Risk",
            "weight": 0.15,
            "source": "derived_raw",
            "formula": "sum(GRUP_RISK) / sum(RISK)",
            "direction": "lower_better",
            "description": "Grup bağlantılı risklerin toplam riskteki payı.",
        },
    },

    # =======================================================================
    # 3. TEMİNAT YETERLİLİĞİ
    # =======================================================================
    "collateral_adequacy": {
        "total_collateral_ratio": {
            "label": "Toplam Teminat / Risk Oranı",
            "weight": 0.25,
            "source": "pivot",
            "col": "TOPLAM_TA_ORANI",
            "direction": "higher_better",
            "description": "Ağırlıklı teminat tutarı / toplam risk.",
        },
        "collateral_ex_vehicle_ratio": {
            "label": "Taşıt Hariç Teminat Oranı",
            "weight": 0.25,
            "source": "pivot",
            "col": "TASIT_HARIC_TA_ORANI",
            "direction": "higher_better",
            "description": "Taşıt rehni hariç teminat oranı — daha likit teminat kalitesi.",
        },
        "yi_npl_collateral_ratio": {
            "label": "Yİ+Takip Taşıtsız Teminat Oranı",
            "weight": 0.25,
            "source": "pivot",
            "col": "TASIT_HARIC_YI_TAKIP_TA_ORANI",
            "direction": "higher_better",
            "description": "Sorunlu portföyde taşıt hariç teminat yeterliliği.",
        },
        "real_estate_share": {
            "label": "Gayrimenkul İpotek Payı",
            "weight": 0.15,
            "source": "derived_raw",
            "formula": "sum(gayrimenkul_ipotegi_all) / sum(weighted_teminat_total)",
            "direction": "higher_better",
            "description": "Gayrimenkul teminatın toplam teminattaki payı — kalite göstergesi.",
        },
        "deposit_pledge_share": {
            "label": "Mevduat / Nakit Bloke Payı",
            "weight": 0.10,
            "source": "derived_raw",
            "formula": "sum(mevduat_blokesi_all) / sum(weighted_teminat_total)",
            "direction": "higher_better",
            "description": "En likit teminat türünün payı.",
        },
    },

    # =======================================================================
    # 4. ERKEN UYARI ve MİGRASYON
    # =======================================================================
    "early_warning_migration": {
        "yi_migration_trend": {
            "label": "Yakın İzleme Migrasyon Trendi",
            "weight": 0.25,
            "source": "derived_daily",
            "formula": "slope(YAKIN_IZLEME_RISK_GUNLUK / TOPLAM_KREDI_GUNLUK)",
            "direction": "lower_better",
            "description": "Günlük Yİ oranının trendi — yükselen trend erken uyarı.",
        },
        "npl_migration_trend": {
            "label": "Takip Migrasyon Trendi",
            "weight": 0.20,
            "source": "derived_daily",
            "formula": "slope(TAKIP_BAKIYE_GUNLUK / TOPLAM_KREDI_GUNLUK)",
            "direction": "lower_better",
            "description": "Günlük NPL oranının eğimi.",
        },
        "memzuc_deterioration": {
            "label": "Ortalama MEMZUC Bozulma",
            "weight": 0.15,
            "source": "derived",
            "formula": "ORT_MEMZUC - peer_median_memzuc",
            "direction": "lower_better",
            "description": "Müdürün portföy ort. MEMZUC'u eşdeğer gruba göre.",
        },
        "memzuc85_yi_ratio": {
            "label": "MEMZUC≥85 Yİ+Takip Oranı",
            "weight": 0.15,
            "source": "derived",
            "formula": "MEMZUC85_YIT / TOPLAM_MUSTERI_ADEDI",
            "direction": "lower_better",
            "description": "Hem MEMZUC ≥ 85 hem sorunlu olan müşteri oranı.",
        },
        "stage_migration_rate": {
            "label": "Stage Kötüleşme Oranı",
            "weight": 0.15,
            "source": "derived_raw",
            "formula": "count(stage_worsened) / total_customers",
            "direction": "lower_better",
            "description": "IFRS9 stage bazında kötüleşen müşteri oranı.",
        },
        "overdue_signal": {
            "label": "Gecikme Sinyali",
            "weight": 0.10,
            "source": "derived_raw",
            "formula": "count(EN_YUKSEK_GEC_GUN_SAY > 30) / total_customers",
            "direction": "lower_better",
            "description": "30 gün üzeri gecikmesi olan müşteri oranı.",
        },
    },

    # =======================================================================
    # 5. KREDİ TAHSİS DAVRANIŞI (eski "agresif satış" burada eritildi)
    # =======================================================================
    "underwriting_behaviour": {
        "limit_growth_aggression": {
            "label": "Limit Artış Agresifliği",
            "weight": 0.20,
            "source": "derived_raw",
            "formula": "median(SON_2_YIL_MAX_LIMIT_ARTISI / previous_limit)",
            "direction": "lower_better",
            "description": "Son 2 yılda müşteri bazlı max limit artış oranının medyanı.",
        },
        "our_share_vs_sector": {
            "label": "Bankamız Pay Artışı vs Sektör",
            "weight": 0.20,
            "source": "derived_raw",
            "formula": "avg(BANKAMIZ_LIMIT growth) - avg(BANKACILIK_LIMIT growth)",
            "direction": "lower_better",
            "description": "Bankamızın limit büyümesi sektör büyümesinden ne kadar ayrışıyor.",
        },
        "authorization_breach_tendency": {
            "label": "Yetki Limiti Aşım Eğilimi",
            "weight": 0.15,
            "source": "derived_raw",
            "formula": "count(RISK > SUBE_IKRAZ_LIMITI) / total_customers",
            "direction": "lower_better",
            "description": "Müşteri riskinin şube ikraz limitini aştığı durum oranı.",
        },
        "bkm_turnover_alignment": {
            "label": "BKM Ciro / Limit Tutarlılığı",
            "weight": 0.15,
            "source": "derived_raw",
            "formula": "correlation(BKM_CIRO_LAST_YEAR, FIRMA_LIMIT)",
            "direction": "higher_better",
            "description": "Müşterinin reel cirosuna oranla verilen limit tutarlılığı.",
        },
        "new_vintage_quality": {
            "label": "Yeni Vintage Kalitesi",
            "weight": 0.15,
            "source": "derived_raw",
            "formula": "npl_rate(ILK_KREDI_TAHSIS_TRH within last 2yr)",
            "direction": "lower_better",
            "description": "Son 2 yılda tahsis edilmiş kredilerin bozulma oranı.",
        },
        "transfer_in_deterioration": {
            "label": "Devir Sonrası Bozulma",
            "weight": 0.15,
            "source": "derived_raw",
            "formula": "npl_rate(DEVIR_MI == True)",
            "direction": "lower_better",
            "description": "Devir alınan müşterilerde bozulma — seçicilik göstergesi.",
        },
    },

    # =======================================================================
    # 6. TAHSİLAT ve GERİ KAZANIM
    # =======================================================================
    "recovery_performance": {
        "recovery_ratio": {
            "label": "Tahsilat / İntikal Oranı",
            "weight": 0.35,
            "source": "derived_raw",
            "formula": "sum(TAHSIL_EDILEN_ANAPARA) / sum(INTIKAL_TUTARI)",
            "direction": "higher_better",
            "description": "Takibe intikal eden tutardan ne kadarı tahsil edildi.",
        },
        "current_year_recovery": {
            "label": "Bu Yıl Tahsilat Oranı",
            "weight": 0.30,
            "source": "derived_raw",
            "formula": "sum(BUYIL_TAHSIL_EDILEN_ANAPARA) / sum(TAKIP_BAKIYE_TP)",
            "direction": "higher_better",
            "description": "Cari yıl tahsilat performansı.",
        },
        "npl_balance_trend": {
            "label": "Takip Bakiye Trendi",
            "weight": 0.35,
            "source": "derived_daily",
            "formula": "slope(TAKIP_BAKIYE_GUNLUK)",
            "direction": "lower_better",
            "description": "Takip bakiyesinin zaman içindeki eğimi — düşüyorsa iyi.",
        },
    },
}

# ---------------------------------------------------------------------------
# Profil Tipleri — skora değil, davranış örüntüsüne göre kümeleme
# ---------------------------------------------------------------------------
PROFILE_TYPES = {
    "risk_accumulator": {
        "label": "Risk Biriktirici",
        "description": "Yüksek NPL/Yİ oranı, yavaş tahsilat, portföy sürekli büyüyor.",
        "trigger_categories": ["portfolio_quality", "recovery_performance"],
        "trigger_direction": "both_weak",
    },
    "concentrated_lender": {
        "label": "Konsantre Kredi Verici",
        "description": "Az sayıda büyük müşteriye bağımlı, HHI yüksek.",
        "trigger_categories": ["concentration_structure"],
        "trigger_direction": "weak",
    },
    "undercollateralized": {
        "label": "Teminat Yetersizi",
        "description": "Teminat oranları sistematik olarak düşük, likit teminat payı az.",
        "trigger_categories": ["collateral_adequacy"],
        "trigger_direction": "weak",
    },
    "aggressive_originator": {
        "label": "Agresif Tahsis Yapan",
        "description": "Hızlı limit artışı, sektör üstü büyüme, yetki aşım eğilimi.",
        "trigger_categories": ["underwriting_behaviour"],
        "trigger_direction": "weak",
    },
    "deterioration_signal": {
        "label": "Bozulma Sinyali Veren",
        "description": "Migrasyon trendi yükselen, MEMZUC kötüleşen, stage bozulan.",
        "trigger_categories": ["early_warning_migration"],
        "trigger_direction": "weak",
    },
    "strong_performer": {
        "label": "Güçlü Performans",
        "description": "Tüm kategorilerde eşdeğer grubun üstünde.",
        "trigger_categories": [],
        "trigger_direction": "all_strong",
    },
}

# ---------------------------------------------------------------------------
# Skor normalizasyon ve eşik değerleri
# ---------------------------------------------------------------------------
SCORE_RANGE = (0, 100)  # 0 = en kötü, 100 = en iyi

# Percentile bazlı eşikler (peer group içinde)
RISK_THRESHOLDS = {
    "critical": 20,    # 0-20  → Acil aksiyon
    "high_risk": 40,   # 21-40 → Yakın takip
    "moderate": 60,     # 41-60 → İzleme
    "acceptable": 80,   # 61-80 → Normal
    "strong": 100,      # 81-100 → Güçlü
}

# Peer group segmentasyon — kademe bazlı karşılaştırma
PEER_GROUP_COLUMN = "KADEME_GRUP"
