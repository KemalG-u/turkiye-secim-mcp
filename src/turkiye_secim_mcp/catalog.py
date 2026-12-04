"""Seçim kataloğu: milletvekili (2011-2023), cumhurbaşkanı (2014-2023), yerel (2019, 2024) ve halkoylaması
(2010, 2017) seçimleri.

``secim_id`` ve ``secim_turu`` YSK Açık Veri API'sinin ``getSecimDetayList`` yanıtından
(2026-12-04) alınmıştır; bunlar kimlik numarasıdır, seçim sonucu değildir.
"""

from __future__ import annotations

from dataclasses import dataclass

LEVELS = ("turkiye", "il", "ilce")

KIND_MV = "milletvekili"
KIND_CB = "cumhurbaskani"
KIND_HOY = "halkoylamasi"
KIND_BYK = "buyuksehir_belediye_baskani"
KIND_BLD = "belediye_baskani"
KINDS = (KIND_MV, KIND_CB, KIND_HOY, KIND_BYK, KIND_BLD)

# Yerel seçimlerde "ilce" düzeyinin anlamı (README ve get_results/list_elections notlarında da yer alır).
NOTE_BYK = ("Büyükşehir belediye başkanlığı: 'il' = o büyükşehir ilinin büyükşehir başkanlığı oyları; 'ilce' = aynı "
            "yarışın ilçe bazında dökümü; 'turkiye' = 30 büyükşehir ilinin toplamıdır (tüm Türkiye değil). Parti "
            "sütunları kişi değil partidir: ortak adayın oyu adayı çıkaran partinin sütununda görünür.")
NOTE_BLD = ("Belediye başkanlığı (il/ilçe merkezi ve belde belediyeleri): 'ilce' düzeyi = belediye; her ilçe merkez "
            "belediyesi ve her belde belediyesi ayrı satırdır (belde: 'İLÇE - BELDE'). Büyükşehir illerinde bu "
            "ilçe belediye başkanlığıdır (büyükşehir başkanlığı ayrı seçimdir). 'il' ve 'turkiye' bir tek yarış değil, "
            "o kapsamdaki bütün belediye başkanlığı yarışlarının oylarının toplamıdır; kazanan çıkarmak için "
            "'ilce' satırlarına bakın. Parti sütunları kişi değil partidir.")


@dataclass(frozen=True)
class Election:
    id: str
    date: str
    name: str
    kind: str  # KINDS
    round: int | None
    secim_id: int
    secim_turu: int  # YSK: 8 mv, 9 cb, 7 halkoylaması, 6 büyükşehir bşk, 2 belediye bşk
    note: str | None = None
    scope_name: str | None = None  # Türkiye düzeyi satırının adı (yerelde "Türkiye" yanıltıcı olur)
    partial: bool = False  # True: seçim yalnız bazı illerde yapıldı (Türkiye toplamı karşılaştırılamaz)

    @property
    def candidate_style(self) -> bool:
        """Sonuçlar adaylar/seçenekler (bagimsizN sütunları) olarak gelir: cumhurbaşkanı ve halkoylaması."""
        return self.kind in (KIND_CB, KIND_HOY)

    @property
    def local(self) -> bool:
        return self.kind in (KIND_BYK, KIND_BLD)

    @property
    def turkiye_name(self) -> str:
        if self.scope_name:
            return self.scope_name
        return "Türkiye (yurt içi)" if self.local else "Türkiye (yurt içi + yurt dışı)"

    def public(self) -> dict:
        out = {
            "id": self.id,
            "date": self.date,
            "name": self.name,
            "kind": self.kind,
            "round": self.round,
            "levels": list(LEVELS),
            "has_ballot_box_live": False,  # sandık düzeyi v0.2
        }
        if self.note:
            out["note"] = self.note
        return out


ELECTIONS: tuple[Election, ...] = (
    Election("2010-09-12-hy", "2010-09-12", "12 Eylül 2010 Anayasa Değişikliği Halkoylaması",
             KIND_HOY, None, 6522, 7,
             note="Seçenekler: EVET / HAYIR ('choices'). API'nin yurt dışı kalemi resmî ilandaki gümrük kapıları "
                  "kaleminden küçüktür; Türkiye toplamı ilandan küçüktür (bkz. caveats)."),
    Election("2011-06-12-mv", "2011-06-12", "12 Haziran 2011 Milletvekili Genel Seçimi (24. dönem)",
             KIND_MV, None, 7468, 8),
    Election("2014-08-10-cb", "2014-08-10", "10 Ağustos 2014 Cumhurbaşkanı Seçimi (12. Cumhurbaşkanı)",
             KIND_CB, 1, 13340, 9),
    Election("2015-06-07-mv", "2015-06-07", "7 Haziran 2015 Milletvekili Genel Seçimi (25. dönem)",
             KIND_MV, None, 13884, 8),
    Election("2015-11-01-mv", "2015-11-01", "1 Kasım 2015 Milletvekili Genel Seçimi (26. dönem)",
             KIND_MV, None, 14868, 8),
    Election("2017-04-16-hy", "2017-04-16", "16 Nisan 2017 Anayasa Değişikliği Halkoylaması",
             KIND_HOY, None, 15575, 7,
             note="Seçenekler: EVET / HAYIR ('choices'). API sayıları resmî ilanla birebir tutar."),
    Election("2018-06-24-mv", "2018-06-24", "24 Haziran 2018 Milletvekili Genel Seçimi (27. dönem)",
             KIND_MV, None, 16300, 8),
    Election("2018-06-24-cb", "2018-06-24", "24 Haziran 2018 Cumhurbaşkanı Seçimi",
             KIND_CB, 1, 16300, 9),
    Election("2019-03-31-byk", "2019-03-31",
             "31 Mart 2019 Mahalli İdareler Genel Seçimi, Büyükşehir Belediye Başkanlığı (30 il)",
             KIND_BYK, None, 16400, 6,
             note=NOTE_BYK + " İstanbul'un bu tarihteki büyükşehir başkanlığı sonucu YSK'nın 6 Mayıs 2019 tarihli "
                  "kararıyla iptal edildi ve 23 Haziran 2019'da yenilendi ('2019-06-23-byk'); resmî kesin sonuç "
                  "(Karar 4577) İstanbul'u içermez, buradaki 'turkiye' toplamı ise iptal edilen 31 Mart İstanbul "
                  "oylarını da içerir.",
             scope_name="30 büyükşehir ilinin toplamı (İstanbul'un iptal edilen 31 Mart oyları dahil)"),
    Election("2019-03-31-bld", "2019-03-31",
             "31 Mart 2019 Mahalli İdareler Genel Seçimi, Belediye Başkanlığı (il, ilçe ve belde belediyeleri)",
             KIND_BLD, None, 16400, 2,
             note=NOTE_BLD + " İptal edilen 4 belde/ilçe belediyesi seçimi (Kırıkkale Keskin, Artvin Yusufeli, "
                  "Denizli Honaz, Adıyaman Besni-Kesmetepe) resmî toplama dahil değildir, API'de vardır.",
             scope_name="Türkiye (tüm belediye başkanlığı yarışlarının toplamı)"),
    Election("2019-06-23-byk", "2019-06-23", "23 Haziran 2019 İstanbul Büyükşehir Belediye Başkanlığı Yenileme Seçimi",
             KIND_BYK, None, 16643, 6,
             note="Yalnız İstanbul'da yapılan yenileme seçimidir (31 Mart sonucunun iptali üzerine). 'turkiye' "
                  "düzeyi = İstanbul; 'il' aynı sonuçtur; 'ilce' = İstanbul'un 39 ilçesinin dökümü. Parti sütunları "
                  "kişi değil partidir: ortak adayın oyu adayı çıkaran partinin sütununda görünür.",
             scope_name="İstanbul (yalnız bu ilde yapılan yenileme seçimi)", partial=True),
    Election("2023-05-14-mv", "2023-05-14",
             "14 Mayıs 2023 Milletvekili Genel Seçimi (28. dönem)",
             KIND_MV, None, 20230, 8),
    Election("2023-05-14-cb", "2023-05-14",
             "14 Mayıs 2023 Cumhurbaşkanı Seçimi, 1. tur",
             KIND_CB, 1, 20230, 9),
    Election("2023-05-28-cb", "2023-05-28",
             "28 Mayıs 2023 Cumhurbaşkanı Seçimi, 2. tur",
             KIND_CB, 2, 20240, 9),
    Election("2024-03-31-byk", "2024-03-31",
             "31 Mart 2024 Mahalli İdareler Genel Seçimi, Büyükşehir Belediye Başkanlığı (30 il)",
             KIND_BYK, None, 20260, 6, note=NOTE_BYK, scope_name="30 büyükşehir ilinin toplamı"),
    Election("2024-03-31-bld", "2024-03-31",
             "31 Mart 2024 Mahalli İdareler Genel Seçimi, Belediye Başkanlığı (il, ilçe ve belde belediyeleri)",
             KIND_BLD, None, 20260, 2,
             note=NOTE_BLD + " İptal edilen 7 belediye seçimi resmî toplama dahil değildir, API'de vardır.",
             scope_name="Türkiye (tüm belediye başkanlığı yarışlarının toplamı)"),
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
    "2010-09-12-hy": "YSK Kararı No 846, 22/09/2010, Resmî Gazete 23 Eylül 2010 sayı 27708 (RG metni okundu; "
                     "https://www.resmigazete.gov.tr/eskiler/2010/09/20100923-10.htm)",
    "2017-04-16-hy": "YSK Kararı No 663, 27/04/2017, Resmî Gazete 27 Nisan 2017 sayı 30050 mükerrer (karar numarası "
                     "RG sayfasından doğrulandı; RG eki taranmış görüntü olduğundan rakamlar AA ve Milliyet "
                     "aktarımlarından alındı)",
    "2019-03-31-byk": "YSK Kararı No 4577, 20/05/2019, Resmî Gazete 22 Mayıs 2019 sayı 30781 1. mükerrer, Liste-2 "
                      "(https://www.ysk.gov.tr/doc/dosyalar/docs/2019MahalliIdareler/KesinSecimSonuclari/2019Mahalli-Liste-2.pdf)",
    "2019-03-31-bld": "YSK Kararı No 4577, 20/05/2019, Resmî Gazete 22 Mayıs 2019 sayı 30781 1. mükerrer, Liste-3 "
                      "(https://www.ysk.gov.tr/doc/dosyalar/docs/2019MahalliIdareler/KesinSecimSonuclari/2019Mahalli-Liste-3.pdf)",
    "2019-06-23-byk": "YSK kesin sonuç eki 'EK-1 23 Haziran 2019 İstanbul Büyükşehir Belediye Başkanı Yenileme Seçimi' "
                      "(https://www.ysk.gov.tr/doc/dosyalar/docs/2019MahalliIdareler/KesinSecimSonuclari/2019Mahalli-IBB.pdf)",
    "2024-03-31-byk": "YSK 31 Mart 2024 Mahalli İdareler Genel Seçimleri Bülteni, 'Resmî Gazete'de yayınlanan kesin "
                      "sonuçlar' bölümü (https://www.ysk.gov.tr/doc/dosyalar/docs/31%20MART%202024%20MAHALL%C4%B0%20"
                      "%C4%B0DARELER%20B%C3%9CLTEN%C4%B0_08_7_2024.pdf, s. 2-3)",
    "2024-03-31-bld": "YSK 31 Mart 2024 Mahalli İdareler Genel Seçimleri Bülteni, 'Resmî Gazete'de yayınlanan kesin "
                      "sonuçlar' bölümü (aynı PDF, Belediye Başkanlığı Seçimleri Sonucu, s. 6-7)",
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

# Seçime özgü, doğrulanmış ham/resmî farkları (her biri resmî ilanla API karşılaştırılarak çıkarıldı; 2026-12-05).
ELECTION_CAVEATS: dict[str, list[str]] = {
    "2010-09-12-hy": [
        "2010: API'nin yurt içi satırı resmî ilanla (YSK Kararı 846) birebir tutar (geçerli oy 37.449.300). API'nin "
        "yurt dışı satırı ise ilandaki gümrük kapıları satırından 36.040 geçerli oy küçüktür; bu yüzden Türkiye "
        "toplamı ilandan küçüktür (geçerli oy API 37.607.997, ilan 37.644.037; EVET API 21.766.674, ilan 21.787.244; "
        "HAYIR API 15.841.323, ilan 15.856.793). Fark nedeni doğrulanamadı. 'turnout_pct' yalnız yurt içi "
        "sandıkların kayıtlı seçmenine göredir (%77,12); resmî ülke geneli katılım %73,71'dir.",
    ],
    "2017-04-16-hy": [
        "2017: API sayıları resmî ilanla birebir tutar (EVET 25.157.463, HAYIR 23.779.141, geçerli oy 48.936.604; "
        "yurt içi geçerli oy 47.528.949, yurt dışı + gümrük 1.407.655). 'turnout_pct' yalnız yurt içi sandıkların "
        "kayıtlı seçmenine göredir (%87,3); basında aktarılan resmî ülke geneli katılım %85,4'tür.",
    ],
    "2019-03-31-byk": [
        "Resmî ilan (YSK Kararı 4577, Liste-2) İstanbul'u içermez (31 Mart sonucu iptal edildi) ve 29 ilin geçerli "
        "oyunu 27.380.276 olarak verir; bu araçtaki 30 il toplamından İstanbul çıkarılınca CHP 7.979.740 ve "
        "AK Parti 12.064.924 ile birebir tutar. İstanbul'un güncel (geçerli) sonucu için '2019-06-23-byk'.",
    ],
    "2019-03-31-bld": [
        "API toplamı resmî ilandan (YSK Kararı 4577, Liste-3: geçerli oy 43.164.371) 29.544 geçerli oy fazladır; bu "
        "fark ilanda sayılmayan 4 iptal belediye seçiminin oylarıyla birebir örtüşür (Keskin 5.197, Yusufeli 4.213, "
        "Honaz 19.024, Besni-Kesmetepe 1.110).",
    ],
    "2019-06-23-byk": [
        "API sayıları YSK kesin sonuç ekiyle birebir tutar (CHP 4.742.082, AK Parti 3.936.068, geçerli oy "
        "8.746.566, oy kullanan 8.925.166). Kayıtlı seçmen API'de 10.570.354, ilanda 10.560.963.",
    ],
    "2024-03-31-byk": [
        "API'nin geçerli oy ve parti oyları, YSK bülteninde Resmî Gazete'de ilan edilen sonuçla birebir tutar "
        "(geçerli oy 35.773.821, CHP 15.024.834, AK Parti 13.037.120).",
    ],
    "2024-03-31-bld": [
        "API toplamı resmî ilandan (geçerli oy 43.036.938) 45.725 geçerli oy fazladır; bu fark ilanda sayılmayan 7 "
        "iptal belediye seçiminin oylarıyla birebir örtüşür (Güzelyurt 1.688, Sağlık 1.555, Pınarbaşı 15.261, "
        "Hilvan 20.963, Güneykaya 647, Akpazar 1.234, Büyükkarıştıran 4.377).",
    ],
}
