"""Pivot (müdür seviyesi) veriden doğrudan alınan veya basit türetmelerle hesaplanan metrikler."""

from __future__ import annotations

import pandas as pd

from mudurseyir.utils.normalize import safe_divide


def compute_pivot_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Pivot dataframe üzerinde türetilmiş metrikleri hesaplar.

    Girdi: müdür bazlı pivot tablo (bir satır = bir müdür-dönem).
    Çıktı: aynı dataframe'e ek sütunlar eklenmiş hali.
    """
    out = df.copy()

    # -- Portföy Kalitesi türetmeleri --
    out["NPL_MUSTERI_ORANI"] = safe_divide(
        out["TAKIP_MUSTERI_ADEDI"], out["TOPLAM_MUSTERI_ADEDI"]
    )
    out["YI_MUSTERI_ORANI"] = safe_divide(
        out["YI_MUSTERI_ADEDI"], out["TOPLAM_MUSTERI_ADEDI"]
    )
    out["MEMZUC85_TOPLAM_ORANI"] = safe_divide(
        out["MEMZUC85_TOPLAM"], out["TOPLAM_MUSTERI_ADEDI"]
    )

    # -- Erken Uyarı türetmeleri --
    out["MEMZUC85_YIT_ORANI"] = safe_divide(
        out["MEMZUC85_YIT"], out["TOPLAM_MUSTERI_ADEDI"]
    )

    return out
