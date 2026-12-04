"""Seçim kataloğu: 2011-2023 milletvekili ve 2014-2023 cumhurbaşkanı seçimleri.

``secim_id`` ve ``secim_turu`` YSK Açık Veri API'sinin ``getSecimDetayList`` yanıtından
(2026-12-04) alınmıştır; bunlar kimlik numarasıdır, seçim sonucu değildir.
"""

from __future__ import annotations

from dataclasses import dataclass

LEVELS = ("turkiye", "il", "ilce")


@dataclass(frozen=True)
class Election:
    id: str
    date: str
    name: str
    kind: str  # "milletvekili" | "cumhurbaskani"
    round: int | None
    secim_id: int
    secim_turu: int  # YSK: 8 = milletvekili, 9 = cumhurbaşkanı

    def public(self) -> dict:
        return {
            "id": self.id,
            "date": self.date,
            "name": self.name,
            "kind": self.kind,
            "round": self.round,
            "levels": list(LEVELS),
            "has_ballot_box_live": False,  # sandık düzeyi v0.2
        }


ELECTIONS: tuple[Election, ...] = (
    Election("2011-06-12-mv", "2011-06-12", "12 Haziran 2011 Milletvekili Genel Seçimi (24. dönem)",
             "milletvekili", None, 7468, 8),
    Election("2014-08-10-cb", "2014-08-10", "10 Ağustos 2014 Cumhurbaşkanı Seçimi (12. Cumhurbaşkanı)",
             "cumhurbaskani", 1, 13340, 9),
    Election("2015-06-07-mv", "2015-06-07", "7 Haziran 2015 Milletvekili Genel Seçimi (25. dönem)",
             "milletvekili", None, 13884, 8),
    Election("2015-11-01-mv", "2015-11-01", "1 Kasım 2015 Milletvekili Genel Seçimi (26. dönem)",
             "milletvekili", None, 14868, 8),
    Election("2018-06-24-mv", "2018-06-24", "24 Haziran 2018 Milletvekili Genel Seçimi (27. dönem)",
             "milletvekili", None, 16300, 8),
    Election("2018-06-24-cb", "2018-06-24", "24 Haziran 2018 Cumhurbaşkanı Seçimi",
             "cumhurbaskani", 1, 16300, 9),
    Election("2023-05-14-mv", "2023-05-14",
             "14 Mayıs 2023 Milletvekili Genel Seçimi (28. dönem)",
             "milletvekili", None, 20230, 8),
    Election("2023-05-14-cb", "2023-05-14",
             "14 Mayıs 2023 Cumhurbaşkanı Seçimi, 1. tur",
             "cumhurbaskani", 1, 20230, 9),
    Election("2023-05-28-cb", "2023-05-28",
             "28 Mayıs 2023 Cumhurbaşkanı Seçimi, 2. tur",
             "cumhurbaskani", 2, 20240, 9),
)

_BY_ID = {e.id: e for e in ELECTIONS}


def get_election(election_id: str) -> Election:
    key = (election_id or "").strip().lower()
    if key in _BY_ID:
        return _BY_ID[key]
    raise KeyError(f"Bilinmeyen seçim '{election_id}'. Geçerli kimlikler: {', '.join(_BY_ID)}")


# Resmî ilan kaynakları (altın sayıların doğrulandığı yerler). "doğrulanamadı" yazanlar için resmî metin bu
# çalışmada doğrudan açılamadı; sayılar birden çok basın aktarımında YSK ilanı olarak birbirini tutuyor.
OFFICIAL_REFERENCES: dict[str, str] = {
    "2011-06-12-mv": "YSK Kararı No 1070, 22/06/2011 (https://www.ysk.gov.tr/doc/karar/dosya/2683/2011-1070.pdf)",
    "2014-08-10-cb": "YSK kesin sonuç ilanı, Ağustos 2014 (Resmî Gazete metni doğrulanamadı; CNN Türk, Sabah ve "
                     "TESAV aktarımları birbirini tutuyor)",
    "2015-06-07-mv": "YSK kesin sonuç kararı, Resmî Gazete mükerrer, Haziran 2015 "
                     "(https://www.ysk.gov.tr/doc/dosyalar/docs/Milletvekili/7Haziran2015/KesinSecimSonuclari/ResmiGazete/D.pdf)",
    "2015-11-01-mv": "YSK kesin sonuç ilanı, Kasım 2015 (Resmî Gazete metni doğrulanamadı; T24, Habertürk ve "
                     "Memurlar.net aktarımları birbirini tutuyor)",
    "2018-06-24-mv": "YSK Kararı 953, Resmî Gazete mükerrer, 4 Temmuz 2018 (Anadolu Ajansı aktarımı: "
                     "https://www.aa.com.tr/tr/secim-2018/kesin-secim-sonuclari-resmi-gazetede/1195102)",
    "2018-06-24-cb": "YSK Kararı 952, Resmî Gazete mükerrer, 4 Temmuz 2018 (Anadolu Ajansı aktarımı: "
                     "https://www.aa.com.tr/tr/secim-2018/kesin-secim-sonuclari-resmi-gazetede/1195102)",
    "2023-05-14-mv": "YSK il kesin sonuç PDF'leri, 14 Mayıs 2023 "
                     "(https://www.ysk.gov.tr/doc/dosyalar/docs/14Mayis2023/KesinSecimSonuclari/HATAY.pdf, il başına)",
    "2023-05-14-cb": "YSK kesin sonuç, Resmî Gazete mükerrer, 18 Mayıs 2023",
    "2023-05-28-cb": "YSK kesin sonuç, Resmî Gazete mükerrer, 1 Haziran 2023",
}
