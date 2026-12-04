"""Parti adı eşleme ve soy zinciri: yalnız kaynaklı, küçük tablo. Uydurma yok.

YSK API'si parti adlarını seçimler arasında çoğunlukla aynı kısaltmayla verir (AK PARTİ, CHP, MHP, SAADET ...);
bu yüzden varsayılan eşleme ``fold(ad)`` eşitliğidir. Aşağıdaki iki tablo yalnızca kaynağı gösterilebilen
istisnaları taşır. Emin olunmayan hiçbir birleşme/devir buraya eklenmemiştir (bkz. raporun "doğrulanamayanlar").
"""

from __future__ import annotations

from .textutil import fold

# Aynı partinin farklı yazımları (kullanıcı girdisi ya da kaynak farkı). Anahtar: fold(yazım) -> kanonik anahtar.
# Bunlar soy zinciri değil, ad biçimidir.
NAME_ALIASES: dict[str, str] = {
    # karar.md §3.5-2 (KANIT): API oy pusulası adı "YEŞİL SOL PARTİ", YSK il PDF'inde "YEŞİLLER VE SOL GELECEK PARTİSİ".
    "yesiller ve sol gelecek partisi": "yesil sol parti",
    "ysp": "yesil sol parti",
    # Yaygın kısaltmalar (yalnız arama kolaylığı).
    "akp": "ak parti",
    "adalet ve kalkinma partisi": "ak parti",
    "cumhuriyet halk partisi": "chp",
    "milliyetci hareket partisi": "mhp",
    "halklarin demokratik partisi": "hdp",
}

# Soy zinciri (yalnız kaynaklı). ``relation`` = "liste_devami": hukuken ayrı partiler; oylar BİRLEŞTİRİLMEZ,
# yalnız not düşülür ve ardılın sayısı ayrı satırda gösterilir.
LINEAGE: tuple[dict, ...] = (
    {
        "from_key": "hdp",
        "from_name": "HDP (Halkların Demokratik Partisi)",
        "to_key": "yesil sol parti",
        "to_name": "YEŞİL SOL PARTİ (Yeşiller ve Sol Gelecek Partisi)",
        "relation": "liste_devami",
        "applies_from_election": "2023-05-14-mv",
        "note": ("HDP, 14 Mayıs 2023'te kendi adıyla aday çıkarmadı; adayları (kapatma davası nedeniyle) "
                 "Yeşil Sol Parti listelerinden seçime girdi. İki parti hukuken ayrıdır; oylar birleştirilmedi, "
                 "karşılaştırmayı yorumlarken bunu göz önünde bulundurun."),
        "sources": [
            "https://www.ntv.com.tr/2023-secim/yesil-sol-partinin-28-donem-milletvekili-aday-listesi-yskya-sunuldu,7pX5O-PDfEquEFcR-XzGhw",
            "https://medyascope.tv/2023/03/15/hdp-son-ana-kadar-bekleyecek-aymnin-tavrina-gore-yesil-sol-parti-ile-secime-girip-girmeme-karari-netlesecek/",
        ],
    },
)

# Eklenmeyenler (kaynak bulunamadı ya da emin olunamadı): ör. 2011 BDP destekli bağımsız adaylar, HAS Parti'nin
# AK Parti'ye katılımı, Saadet/Gelecek/DEVA 2023 liste düzenleri, DEM Parti (HEDEP) adı. Raporda "doğrulanamayanlar".


def canonical_key(name: str) -> str:
    """Parti/aday adının eşleme anahtarı: fold(ad), gerekirse kanonik ada çevrilir."""
    k = fold(name)
    return NAME_ALIASES.get(k, k)


def successors(key: str, election_id: str) -> list[dict]:
    """``key`` partisinin ``election_id`` seçiminde kaynaklı ardılı (varsa)."""
    out = []
    for item in LINEAGE:
        if item["from_key"] == key and election_id >= item["applies_from_election"][:10]:
            out.append(item)
    return out


def public_lineage() -> list[dict]:
    return [dict(i) for i in LINEAGE]
