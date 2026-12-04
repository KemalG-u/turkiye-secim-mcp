"""Dilim 2 seçimlerinin altın sayıları (ağsız, fikstürle). Her sayının RESMÎ kaynağı yanında yazılıdır.

Doğrulama tarihi 2026-12-04/05. "API ham, ilan resmî" ayrımı: API'nin sayısı resmî ilanla birebir tutuyorsa `==`,
tutmuyorsa fark açıkça yazılır ve sınırlanır (yorum: bu paket resmî sonuç yerine geçmez).

2011 milletvekili (12 Haziran 2011)
  Kaynak: YSK Kararı No 1070, 22/06/2011 (https://www.ysk.gov.tr/doc/karar/dosya/2683/2011-1070.pdf):
  AK Parti 21.399.082, CHP 11.155.972, MHP 5.585.513; geçerli oy 42.941.763. Oy kullanan 43.914.948.

2015 Haziran milletvekili (7 Haziran 2015)
  Kaynak: YSK kesin sonuç, Resmî Gazete mükerrer
  (https://www.ysk.gov.tr/doc/dosyalar/docs/Milletvekili/7Haziran2015/KesinSecimSonuclari/ResmiGazete/D.pdf):
  AK Parti 18.867.411, CHP 11.518.139, MHP 7.520.006, HDP 6.058.489; geçerli 46.163.243; oy kullanan 47.507.467.

2015 Kasım milletvekili (1 Kasım 2015)
  Kaynak: YSK kesin sonuç ilanı (Resmî Gazete metni doğrulanamadı; T24, Habertürk, Memurlar.net aktarımları
  birbirini tutuyor): AK Parti 23.681.926, CHP 12.111.812, MHP 5.694.136; geçerli 47.840.231; oy kullanan 48.537.695.
  (HDP: kaynaklar 5.148.065 / 5.148.085 diye ayrışıyor; altın sayıya konmadı.)

2014 cumhurbaşkanı (10 Ağustos 2014)
  Kaynak: YSK kesin sonuç ilanı (Resmî Gazete metni doğrulanamadı; CNN Türk, Sabah, TESAV aktarımları): Erdoğan
  21.000.143, İhsanoğlu 15.587.720, Demirtaş 3.958.048; geçerli oy 40.545.911, bunun 40.019.352'si yurt içi.

2018 cumhurbaşkanı (24 Haziran 2018)
  Kaynak: YSK Kararı 952, Resmî Gazete mükerrer 4 Temmuz 2018 (AA aktarımı
  https://www.aa.com.tr/tr/secim-2018/kesin-secim-sonuclari-resmi-gazetede/1195102), YURT İÇİ: kayıtlı 56.322.632,
  oy kullanan 49.671.344, geçerli 48.562.084, Erdoğan 25.436.238, İnce 14.951.788, Demirtaş 4.039.390,
  Akşener 3.603.858, Karamollaoğlu 434.882, Perinçek 95.928. Genel toplam: geçerli 50.068.627, Erdoğan 26.330.823,
  İnce 15.340.321. API'nin yurt içi sayıları birebir tutar; Türkiye toplamı yurt dışı kaleminde birkaç yüz oy küçüktür.

2018 milletvekili (24 Haziran 2018)
  Kaynak: YSK Kararı 953 (aynı AA aktarımı): geçerli oy 50.137.175; AK Parti 21.338.693 (ittifak dağıtımı dahil),
  HDP 5.867.302; bağımsız adaylar 75.630. API ham: AK Parti 20.981.381 (ittifak oyları dağıtılmamış), bağımsız
  75.630 (birebir), geçerli 50.136.265 (910 oy fark).
"""

from __future__ import annotations

import pytest
from fastmcp import Client

from turkiye_secim_mcp.catalog import get_election
from turkiye_secim_mcp.textutil import fold


async def call(mcp, name, **args):
    async with Client(mcp) as client:
        result = await client.call_tool(name, args)
    return result.structured_content if result.structured_content is not None else result.data


def votes(res: dict, key: str, listname: str = "parties") -> int:
    for p in res[listname]:
        if fold(p["name"]) == fold(key):
            return p["votes"]
    raise AssertionError(f"{key} yok: {[p['name'] for p in res[listname]]}")


async def test_2011_mv_golden(mcp):
    r = await call(mcp, "get_results", election="2011-06-12-mv")
    assert votes(r, "AK PARTİ") == 21_399_082
    assert votes(r, "CHP") == 11_155_972
    assert votes(r, "MHP") == 5_585_513
    assert r["valid_votes"] == 42_941_763
    assert r["voters_who_voted_incl_abroad"] == 43_914_948
    assert not any("ittifak oyları" in c.lower() or "alliance_marked" in c for c in r["caveats"])  # 2011'de ittifak yok


async def test_2015_june_mv_golden(mcp):
    r = await call(mcp, "get_results", election="2015-06-07-mv")
    assert votes(r, "AK PARTİ") == 18_867_411
    assert votes(r, "CHP") == 11_518_139
    assert votes(r, "MHP") == 7_520_006
    assert votes(r, "HDP") == 6_058_489
    assert r["valid_votes"] == 46_163_243
    assert r["voters_who_voted_incl_abroad"] == 47_507_467


async def test_2015_november_mv_golden(mcp):
    r = await call(mcp, "get_results", election="2015-11-01-mv")
    assert votes(r, "AK PARTİ") == 23_681_926
    assert votes(r, "CHP") == 12_111_812
    assert votes(r, "MHP") == 5_694_136
    assert r["valid_votes"] == 47_840_231
    assert r["voters_who_voted_incl_abroad"] == 48_537_695


async def test_2014_cb_golden(mcp):
    r = await call(mcp, "get_results", election="2014-08-10-cb")
    c = {x["name"]: x["votes"] for x in r["candidates"]}
    assert c["RECEP TAYYİP ERDOĞAN"] == 21_000_143
    assert c["EKMELEDDİN MEHMET İHSANOĞLU"] == 15_587_720
    assert c["SELAHATTİN DEMİRTAŞ"] == 3_958_048
    assert r["valid_votes"] == 40_545_911
    assert r["breakdown"]["yurt_ici"]["valid_votes"] == 40_019_352
    assert r["candidates"][0]["pct_of_valid"] == 51.79


async def test_2018_cb_golden_domestic_exact_total_close(mcp, service):
    r = await call(mcp, "get_results", election="2018-06-24-cb")
    assert r["breakdown"]["yurt_ici"]["voters_who_voted"] == 49_671_344
    assert r["breakdown"]["yurt_ici"]["valid_votes"] == 48_562_084
    # yurt içi aday oyları: ilan ile birebir (Resmî Gazete 952)
    e = get_election("2018-06-24-cb")
    dom, _abr, _ = service._turkiye_rows(e)
    names, _ = service.slot_names(e, dom)
    dom_votes = {names[k]: v for k, v in dom.items() if k in names}
    assert dom_votes["RECEP TAYYİP ERDOĞAN"] == 25_436_238
    assert dom_votes["MUHARREM İNCE"] == 14_951_788
    assert dom_votes["SELAHATTİN DEMİRTAŞ"] == 4_039_390
    assert dom_votes["MERAL AKŞENER"] == 3_603_858
    assert dom_votes["TEMEL KARAMOLLAOĞLU"] == 434_882
    assert dom_votes["DOĞU PERİNÇEK"] == 95_928
    # Türkiye toplamı: ilandan yüz binde birkaç küçük (yurt dışı kalemi); sapma sınırlı ve belgeli
    erd = {x["name"]: x["votes"] for x in r["candidates"]}["RECEP TAYYİP ERDOĞAN"]
    assert erd == 26_330_141 and abs(erd - 26_330_823) / 26_330_823 < 0.0001
    assert abs(r["valid_votes"] - 50_068_627) / 50_068_627 < 0.0001
    assert any("26.330.823" in c for c in r["caveats"])


async def test_2018_mv_golden_raw_vs_declared(mcp):
    r = await call(mcp, "get_results", election="2018-06-24-mv")
    assert r["independents_total_votes"] == 75_630                  # ilanla birebir
    assert abs(r["valid_votes"] - 50_137_175) / 50_137_175 < 0.0001  # 910 oy fark, belgeli
    assert votes(r, "AK PARTİ") == 20_981_381                       # ham
    assert votes(r, "AK PARTİ") != 21_338_693                       # ilan: ittifak oyları dahil
    assert r["alliance_marked_votes_raw"] and any("ittifak" in fold(c) for c in r["caveats"])


@pytest.mark.parametrize("eid", ["2011-06-12-mv", "2014-08-10-cb", "2015-06-07-mv", "2015-11-01-mv",
                                 "2018-06-24-mv", "2018-06-24-cb"])
async def test_new_election_province_and_sources(mcp, eid):
    r = await call(mcp, "get_results", election=eid, province="Hatay")
    assert r["data_label"] == "ham" and r["sources"] and r["snapshot_date"] and r["caveats"]
    assert r["valid_votes"] > 0 and 60 < r["turnout_pct"] < 100
