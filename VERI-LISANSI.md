# Veri lisansı / Data licence

**Türkçe.** Bu paketin kodu MIT lisanslıdır (`LICENSE`). Seçim verisi **Yüksek Seçim Kurulu'na (YSK)** aittir. Bu paket **veri içermez**: yazılım, kullanıcının makinesinde ilk çalıştırmada sorulan veriyi YSK Açık Veri Portalı'ndan (`https://acikveri.ysk.gov.tr/`) indirir ve kullanıcı önbellek dizininde saklar. Bu depoya yalnız testlerin gerektirdiği, kaynak ve tarih notlu en küçük API yanıt parçaları (`tests/fixtures`) konmuştur.

- Kaynak gösterimi: YSK Açık Veri Portalı. Her araç yanıtı `sources` ve `snapshot_date` alanlarıyla kaynağı ve indirme tarihini verir; bu bilgiyi alıntılarınızda koruyun.
- YSK için açık bir lisans/kullanım şartı metni bulunamadı (kontrol: 2026-12-04). YSK, açık veri broşüründe verilerin herkesin kullanımına uygun olduğunu belirtir; bu yazılı bir yeniden dağıtım izni değildir. Bu nedenle veri paketle dağıtılmaz.
- Buradaki sayılar YSK API'sinin **ham** sandık toplamlarıdır ve resmî ilan edilen kesin sonuç yerine geçmez.
- Veri kullanımınızdan doğan sorumluluk kullanıcıya aittir. Hukuki görüş değildir.

**English.** The code is MIT-licensed (`LICENSE`). The election data belongs to the **Supreme Election Council of Türkiye (YSK)**. This package **ships no data**: on first use the software downloads what you query from the YSK Open Data Portal into your own user cache. Only minimal API response fragments needed by the tests (with source and date notes) are kept in `tests/fixtures`.

- Attribution: YSK Open Data Portal. Every tool response carries `sources` and `snapshot_date`; keep them when you cite.
- No explicit licence text for YSK data was found (checked 2026-12-04). YSK's leaflet says the data is suitable for everyone's use; that is not a written redistribution permission, hence no data is redistributed.
- Figures are RAW ballot-box totals from the API and do not replace the officially declared results.
- Not legal advice.
