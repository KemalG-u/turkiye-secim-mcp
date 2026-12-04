"""Dilim 3 seçimlerinin altın sayıları: halkoylamaları (2010, 2017) ve yerel seçimler (2019, 2024). Ağsız, fikstürle.

Her sayının kaynağı yanında yazılıdır; doğrulama tarihi 2026-12-05. "Resmî" = YSK/Resmî Gazete metni açılıp okundu.
"API ham, ilan resmî": API'nin sayısı ilanla birebir tutuyorsa `==`; tutmuyorsa fark açıkça yazılı ve açıklanmıştır.

2010 halkoylaması (12 Eylül 2010)
  Kaynak (RESMÎ, RG metni okundu): YSK Kararı No 846, 22/09/2010, Resmî Gazete 23 Eylül 2010 sayı 27708
  (https://www.resmigazete.gov.tr/eskiler/2010/09/20100923-10.htm). Yurt içi (gümrük hariç): kayıtlı 49.495.493, oy
  kullanan 38.172.800, geçerli 37.449.300, geçersiz 723.500 (API ile birebir). Ülke geneli: geçerli 37.644.037,
  EVET 21.787.244, HAYIR 15.856.793; API'nin yurt dışı kalemi ilandaki gümrük kapıları kaleminden 36.040 geçerli oy
  küçük olduğundan API Türkiye toplamı: geçerli 37.607.997, EVET 21.766.674, HAYIR 15.841.323.

2017 halkoylaması (16 Nisan 2017)
  Kaynak: YSK Kararı No 663, 27/04/2017, Resmî Gazete 27 Nisan 2017 sayı 30050 mükerrer (karar numarası RG sayfasından
  doğrulandı; ekin metni taranmış görüntü, rakamlar AA ve Milliyet aktarımı = BASIN AKTARIMI): EVET 25.157.463,
  HAYIR 23.779.141, geçerli 48.936.604; yurt içi: oy kullanan 48.374.576, geçerli 47.528.949; yurt dışı 1.325.682 +
  gümrük 98.597 oy kullanan, geçerli 1.309.821 + 97.834 = 1.407.655. API ile birebir.

31 Mart 2019 büyükşehir belediye başkanlığı
  Kaynak (RESMÎ): YSK Kararı 4577, 20/05/2019, RG 22 Mayıs 2019 (30781 1. mükerrer), Liste-2: İstanbul HARİÇ 29 il:
  geçerli 27.380.276, CHP 7.979.740, AK Parti 12.064.924. API 30 il toplamı - İstanbul (31 Mart, sonradan iptal:
  CHP 4.169.765, AK Parti 4.156.036, geçerli 8.549.822) bunlarla birebir tutar.
31 Mart 2019 belediye başkanlığı
  Kaynak (RESMÎ): aynı karar, Liste-3: geçerli 43.164.371. API 43.193.915; fark 29.544 = ilanda sayılmayan 4 iptal belediye
  seçiminin geçerli oyu (Keskin 5.197 + Yusufeli 4.213 + Honaz 19.024 + Besni-Kesmetepe 1.110).
23 Haziran 2019 İstanbul büyükşehir yenileme
  Kaynak (RESMÎ): YSK kesin sonuç eki EK-1 (https://www.ysk.gov.tr/doc/dosyalar/docs/2019MahalliIdareler/
  KesinSecimSonuclari/2019Mahalli-IBB.pdf): oy kullanan 8.925.166, geçerli 8.746.566, CHP 4.742.082, AK Parti 3.936.068.
  API ile birebir (kayıtlı seçmen API 10.570.354, ilan 10.560.963).

31 Mart 2024 büyükşehir belediye başkanlığı
  Kaynak (RESMÎ): YSK 31 Mart 2024 Mahalli İdareler Bülteni, RG'de yayınlanan kesin sonuçlar (s. 2-3): oy kullanan
  37.393.632, geçerli 35.773.821, CHP 15.024.834, AK Parti 13.037.120, Yeniden Refah 2.185.006, DEM 1.817.202.
  API ile birebir. İstanbul: CHP 4.438.727, AK Parti 3.431.871 (BASIN AKTARIMI: Cumhuriyet/AA, Wikipedia; YSK kesin).
31 Mart 2024 belediye başkanlığı
  Kaynak (RESMÎ): aynı bülten s. 6-7: geçerli 43.036.938. API 43.082.663; fark 45.725 = ilanda sayılmayan 7 iptal belediye
  seçiminin geçerli oyu (Güzelyurt 1.688, Aksaray Merkez-Sağlık 1.555, Pınarbaşı 15.261, Hilvan 20.963,
  Yıldızeli-Güneykaya 647, Mazgirt-Akpazar 1.234, Lüleburgaz-Büyükkarıştıran 4.377).
"""

from __future__ import annotations

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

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


# ---------------------------------------------------------------- halkoylaması
async def test_2010_referendum_golden(mcp):
    r = await call(mcp, "get_results", election="2010-09-12-hy")
    assert "choices" in r and "parties" not in r and "candidates" not in r
    assert [c["name"] for c in r["choices"]] == ["EVET", "HAYIR"]
    # yurt içi satırı RG ile birebir
    assert r["breakdown"]["yurt_ici"]["voters_who_voted"] == 38_172_800
    assert r["breakdown"]["yurt_ici"]["valid_votes"] == 37_449_300
    # Türkiye toplamı: API (yurt dışı kalemi gümrükten küçük), fark belgeli ve sınırlı
    assert votes(r, "EVET", "choices") == 21_766_674 and votes(r, "HAYIR", "choices") == 15_841_323
    assert r["valid_votes"] == 37_607_997
    assert abs(votes(r, "EVET", "choices") - 21_787_244) / 21_787_244 < 0.001
    assert abs(votes(r, "HAYIR", "choices") - 15_856_793) / 15_856_793 < 0.001
    assert r["choices"][0]["pct_of_valid"] == 57.88
    assert any("36.040" in c for c in r["caveats"]) and any("'choices'" in c for c in r["caveats"])


async def test_2017_referendum_golden_exact(mcp):
    r = await call(mcp, "get_results", election="2017-04-16-hy")
    assert votes(r, "EVET", "choices") == 25_157_463
    assert votes(r, "HAYIR", "choices") == 23_779_141
    assert r["valid_votes"] == 48_936_604
    assert r["breakdown"]["yurt_ici"]["voters_who_voted"] == 48_374_576
    assert r["breakdown"]["yurt_ici"]["valid_votes"] == 47_528_949
    assert r["breakdown"]["yurt_disi"]["valid_votes"] == 1_407_655
    assert r["choices"][0]["pct_of_valid"] == 51.41 and r["choices"][1]["pct_of_valid"] == 48.59


async def test_referendum_province_and_district(mcp):
    il = await call(mcp, "get_results", election="2017-04-16-hy", province="Hatay")
    ic = await call(mcp, "get_results", election="2017-04-16-hy", province="Hatay", district="Antakya")
    assert il["valid_votes"] > ic["valid_votes"] > 0
    assert votes(il, "HAYIR", "choices") > votes(il, "EVET", "choices")


async def test_referendum_compare_and_rank(mcp):
    c = await call(mcp, "compare_elections", election_a="2010-09-12-hy", election_b="2017-04-16-hy",
                   province="Hatay", level="ilce", party="evet", top_n=50)
    # 2010'da Hatay'ın 11 ilçesi vardı (Hatay Merkez); 2017'de Antakya/Arsuz/Defne/Payas ayrı ilçe: eşleşmeyenler sayılır
    assert c["rows_total"] == 11 and c["unmatched"]["only_in_a"] == 1 and c["unmatched"]["only_in_b"] == 4
    top = await call(mcp, "compare_elections", election_a="2010-09-12-hy", election_b="2017-04-16-hy",
                     province="Hatay")
    names = {x["name"] for x in top["unit"]["parties"]}
    assert names == {"EVET", "HAYIR"} and top["unit"]["parties"][0]["delta_pp"] is not None
    rk = await call(mcp, "rank_districts", election="2017-04-16-hy", party="hayir", province="Hatay", top_n=3)
    assert rk["rows"][0]["value"] >= rk["rows"][1]["value"] >= rk["rows"][2]["value"]


# ---------------------------------------------------------------- 2019 yerel
async def test_2019_buyuksehir_golden_matches_official_without_istanbul(mcp):
    t = await call(mcp, "get_results", election="2019-03-31-byk")
    ist = await call(mcp, "get_results", election="2019-03-31-byk", province="İstanbul")
    assert votes(ist, "CHP") == 4_169_765 and votes(ist, "AK PARTİ") == 4_156_036   # 31 Mart (sonradan iptal)
    assert ist["valid_votes"] == 8_549_822
    # RG Liste-2 (İstanbul hariç): birebir
    assert t["valid_votes"] - ist["valid_votes"] == 27_380_276
    assert votes(t, "CHP") - votes(ist, "CHP") == 7_979_740
    assert votes(t, "AK PARTİ") - votes(ist, "AK PARTİ") == 12_064_924
    assert t["scope"]["name"].startswith("30 büyükşehir") and "alliance_marked_votes_raw" not in t
    assert any("4577" in c for c in t["caveats"]) and any("iptal" in c for c in t["caveats"])


async def test_2019_belediye_golden_gap_equals_cancelled_municipalities(mcp):
    t = await call(mcp, "get_results", election="2019-03-31-bld")
    assert t["valid_votes"] == 43_193_915
    cancelled = [("Kırıkkale", "Keskin", 5_197), ("Artvin", "Yusufeli", 4_213), ("Denizli", "Honaz", 19_024),
                 ("Adıyaman", "Besni - Kesmetepe", 1_110)]
    total = 0
    for prov, dist, expect in cancelled:
        r = await call(mcp, "get_results", election="2019-03-31-bld", province=prov, district=dist)
        assert r["valid_votes"] == expect, (dist, r["valid_votes"])
        total += r["valid_votes"]
    assert total == 29_544
    assert t["valid_votes"] - total == 43_164_371                       # RG Liste-3 geçerli oy, birebir
    assert any("29.544" in c for c in t["caveats"])


async def test_2019_istanbul_rerun_golden_exact(mcp):
    r = await call(mcp, "get_results", election="2019-06-23-byk")
    assert votes(r, "CHP") == 4_742_082 and votes(r, "AK PARTİ") == 3_936_068
    assert r["valid_votes"] == 8_746_566 and r["voters_who_voted"] == 8_925_166
    assert r["parties"][0]["pct_of_valid"] == 54.22 and r["scope"]["name"].startswith("İstanbul")
    same = await call(mcp, "get_results", election="2019-06-23-byk", province="İstanbul")
    assert same["valid_votes"] == r["valid_votes"]


async def test_istanbul_annulled_vs_rerun_compare(mcp):
    c = await call(mcp, "compare_elections", election_a="2019-03-31-byk", election_b="2019-06-23-byk",
                   province="İstanbul", party="chp")
    chp = c["unit"]["parties"][0]
    assert chp["votes_a"] == 4_169_765 and chp["votes_b"] == 4_742_082
    assert chp["delta_votes"] == 572_317 and chp["delta_pp"] == 5.45
    with pytest.raises(ToolError, match="yalnız bazı illerde"):               # Türkiye toplamları aynı kapsamda değil
        await call(mcp, "compare_elections", election_a="2019-03-31-byk", election_b="2019-06-23-byk")


# ---------------------------------------------------------------- 2024 yerel
async def test_2024_buyuksehir_golden_exact(mcp):
    r = await call(mcp, "get_results", election="2024-03-31-byk")
    assert r["valid_votes"] == 35_773_821 and r["voters_who_voted"] == 37_393_632
    assert votes(r, "CHP") == 15_024_834 and votes(r, "AK PARTİ") == 13_037_120
    assert votes(r, "YENİDEN REFAH") == 2_185_006 and votes(r, "DEM PARTİ") == 1_817_202
    ist = await call(mcp, "get_results", election="2024-03-31-byk", province="İstanbul")
    assert votes(ist, "CHP") == 4_438_727 and votes(ist, "AK PARTİ") == 3_431_871   # basın aktarımı (YSK kesin)
    assert any("birebir" in c for c in r["caveats"])


async def test_2024_belediye_golden_gap_equals_cancelled_municipalities(mcp):
    t = await call(mcp, "get_results", election="2024-03-31-bld")
    assert t["valid_votes"] == 43_082_663
    cancelled = [("Aksaray", "Güzelyurt", 1_688), ("Aksaray", "Aksaray Merkez - Sağlık", 1_555),
                 ("Kayseri", "Pınarbaşı", 15_261), ("Şanlıurfa", "Hilvan", 20_963),
                 ("Sivas", "Yıldızeli - Güneykaya", 647), ("Tunceli", "Mazgirt - Akpazar", 1_234),
                 ("Kırklareli", "Lüleburgaz - Büyükkarıştıran", 4_377)]
    total = 0
    for prov, dist, expect in cancelled:
        r = await call(mcp, "get_results", election="2024-03-31-bld", province=prov, district=dist)
        assert r["valid_votes"] == expect, (dist, r["valid_votes"])
        total += r["valid_votes"]
    assert total == 45_725
    assert t["valid_votes"] - total == 43_036_938                       # YSK bülteni (RG ilanı), birebir
    assert any("45.725" in c for c in t["caveats"])


# ---------------------------------------------------------------- yerelde düzey anlamı
async def test_local_levels_municipality_semantics(mcp):
    il = await call(mcp, "get_results", election="2019-03-31-bld", province="Adıyaman")
    centre = await call(mcp, "get_results", election="2019-03-31-bld", province="Adıyaman", district="Besni")
    belde = await call(mcp, "get_results", election="2019-03-31-bld", province="Adıyaman", district="Besni - Kesmetepe")
    assert centre["scope"]["name"] == "Besni" and belde["scope"]["name"] == "Besni - Kesmetepe"
    assert centre["valid_votes"] == 17_689 and belde["valid_votes"] == 1_110
    assert centre["scope"]["district_id"] != belde["scope"]["district_id"]        # belde kendi kimliğiyle
    # il = bütün belediye başkanlığı yarışlarının toplamı: ilçe satırlarının toplamına eşit
    t = await call(mcp, "get_turnout", election="2019-03-31-bld", level="ilce", province="Adıyaman", top_n=50)
    assert sum(x["valid_votes"] for x in t["rows"]) == il["valid_votes"] == t["scope_total"]["valid_votes"] == 232_720
    assert any("Kesmetepe" in x["name"] for x in t["rows"]) and t["rows_total"] == 23
    # merkez adı ("Adıyaman") belde adlarıyla karışmaz: tek merkez belediyesi seçilir
    merkez = await call(mcp, "get_results", election="2019-03-31-bld", province="Adıyaman", district="Adıyaman")
    assert merkez["scope"]["name"] == "Adıyaman Merkez" and merkez["valid_votes"] == 123_641


async def test_local_election_notes_and_listing(mcp):
    out = await call(mcp, "list_elections", kind="belediye_baskani")
    assert [e["id"] for e in out["elections"]] == ["2019-03-31-bld", "2024-03-31-bld"]
    assert all("belediye" in e["note"].lower() and "ilce" in e["note"] for e in out["elections"])
    big = await call(mcp, "list_elections", kind="buyuksehir_belediye_baskani")
    assert [e["id"] for e in big["elections"]] == ["2019-03-31-byk", "2019-06-23-byk", "2024-03-31-byk"]
    hoy = await call(mcp, "list_elections", kind="halkoylamasi")
    assert [e["id"] for e in hoy["elections"]] == ["2010-09-12-hy", "2017-04-16-hy"]
    r = await call(mcp, "get_results", election="2024-03-31-bld", province="Hatay")
    assert r["election"]["note"] and any("ittifak sütunu yoktur" in c for c in r["caveats"])
    with pytest.raises(ToolError, match="türündedir"):
        await call(mcp, "get_results", election="2024-03-31-bld", office="milletvekili")


async def test_search_place_in_local_election_finds_belde(mcp):
    r = await call(mcp, "search_place", query="kesmetepe", election="2019-03-31-bld")
    assert r["places"][0]["name"] == "Besni - Kesmetepe" and r["index_election"] == "2019-03-31-bld"
    # varsayılan arama yerel seçim satırlarını kullanmaz (belde adları ilçe dizinine karışmaz)
    d = await call(mcp, "search_place", query="kesmetepe")
    assert d["index_election"] == "2023-05-14-mv" and d["places"] == []
    # seçim verilince yalnız o seçimin birimleri
    ilce = await call(mcp, "search_place", query="adıyaman", level="ilce", election="2019-03-31-bld", limit=10)
    assert [p["name"] for p in ilce["places"]] == ["Adıyaman Merkez", "Adıyaman Merkez - Kömür",
                                                    "Adıyaman Merkez - Yaylakonak"]


async def test_local_turnout_rank_compare(mcp):
    t = await call(mcp, "get_turnout", election="2024-03-31-byk", level="il", top_n=5)
    assert t["rows_total"] == 4 and t["scope_total"]["name"] == "30 büyükşehir ilinin toplamı"
    rk = await call(mcp, "rank_districts", election="2024-03-31-bld", party="chp", province="Hatay", top_n=3)
    assert rk["rows_total"] == 15 and any("belediye" in c.lower() for c in rk["caveats"])
    ch = await call(mcp, "rank_districts", election="2024-03-31-bld", party="chp", metric="change_vs",
                    compare_to="2019-03-31-bld", province="Hatay", top_n=3)
    assert ch["unmatched"]["only_in_a"] == 0 and ch["rows"][0]["delta_pp"] >= ch["rows"][1]["delta_pp"]
    c = await call(mcp, "compare_elections", election_a="2019-03-31-byk", election_b="2024-03-31-byk",
                   party="chp")
    cell = c["unit"]["parties"][0]
    assert cell["votes_a"] == 12_149_505 and cell["votes_b"] == 15_024_834
    assert c["scope"]["name"].startswith("Toplam:")
    mix = await call(mcp, "compare_elections", election_a="2018-06-24-mv", election_b="2019-03-31-bld",
                     province="Hatay", party="chp")
    assert any("farklı yarışların" in x for x in mix["caveats"]) and any("yerel" in x.lower() for x in mix["caveats"])


async def test_every_new_election_has_sources_and_snapshot(mcp):
    for eid in ("2010-09-12-hy", "2017-04-16-hy", "2019-03-31-byk", "2019-03-31-bld", "2019-06-23-byk",
                "2024-03-31-byk", "2024-03-31-bld"):
        r = await call(mcp, "get_results", election=eid, province="Hatay") if eid != "2019-06-23-byk" else \
            await call(mcp, "get_results", election=eid, province="İstanbul")
        assert r["data_label"] == "ham" and r["sources"] and r["snapshot_date"] and r["caveats"] and r["valid_votes"] > 0
