"""Bellek içi MCP istemcisiyle araç çağrıları (ağsız, fikstürle).

Altın sayılar:
- Hatay 2023 milletvekili: kayıtlı 1.062.886, oy kullanan 883.802, katılım %83,15, geçerli oy 864.726.
  Kaynak: YSK il kesin sonuç PDF'i
  https://www.ysk.gov.tr/doc/dosyalar/docs/14Mayis2023/KesinSecimSonuclari/HATAY.pdf
  (karar.md §3.2, 2026-12-04'te indirilip okundu). Aynı PDF'te AK Parti 'çevre oyu' 290.055; API ham 286.568.
- Cumhurbaşkanı 1. tur (14 Mayıs 2023), Türkiye: geçerli oy 54.796.049; Erdoğan 27.133.849, Kılıçdaroğlu
  24.595.178, Oğan 2.831.239, İnce 235.783. Kaynak: YSK kesin sonuç, Resmî Gazete mükerrer (18 Mayıs 2023);
  rakamlar basın aktarımlarından teyit edildi (Hürriyet, Cumhuriyet, BirGün; 2026-12-04 taraması).
- Cumhurbaşkanı 2. tur (28 Mayıs 2023), Türkiye: Erdoğan 27.834.589, Kılıçdaroğlu 25.504.724 (toplam
  geçerli 53.339.313). Kaynak: YSK kesin sonuç, Resmî Gazete mükerrer (1 Haziran 2023); bkz.
  https://www.iletisim.gov.tr/turkce/haberler/detay/cumhurbaskani-secimi-ikinci-oylamasinin-kesin-sonuclari-resmi-gazetede-yayimlandi
"""

from __future__ import annotations

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from turkiye_secim_mcp.textutil import fold


async def call(mcp, name, **args):
    async with Client(mcp) as client:
        result = await client.call_tool(name, args)
    data = result.structured_content
    if data is None:
        data = result.data
    return data


async def test_tools_are_listed(mcp):
    async with Client(mcp) as client:
        names = {t.name for t in await client.list_tools()}
    assert names == {"list_elections", "search_place", "get_results", "get_turnout", "compare_elections",
                     "rank_districts", "get_sources", "prepare_data"}


async def test_list_elections(mcp):
    out = await call(mcp, "list_elections")
    ids = [e["id"] for e in out["elections"]]
    assert ids == ["2010-09-12-hy", "2011-06-12-mv", "2014-08-10-cb", "2015-06-07-mv", "2015-11-01-mv",
                   "2017-04-16-hy", "2018-06-24-mv", "2018-06-24-cb", "2019-03-31-byk", "2019-03-31-bld",
                   "2019-06-23-byk", "2023-05-14-mv", "2023-05-14-cb", "2023-05-28-cb", "2024-03-31-byk",
                   "2024-03-31-bld"]
    only = await call(mcp, "list_elections", kind="cumhurbaskani")
    assert [e["round"] for e in only["elections"]] == [1, 1, 1, 2]
    since = await call(mcp, "list_elections", year_from=2018, kind="milletvekili")
    assert [e["id"] for e in since["elections"]] == ["2018-06-24-mv", "2023-05-14-mv"]
    assert out["data_label"] == "ham"


@pytest.mark.parametrize("query,expect_name,expect_level", [
    ("hatay", "Hatay", "il"),
    ("HATAY", "Hatay", "il"),
    ("urfa", "Şanlıurfa", "il"),
    ("İskenderun", "İskenderun", "ilce"),
    ("iskenderun", "İskenderun", "ilce"),
    ("ISKENDERUN", "İskenderun", "ilce"),
])
async def test_search_place_turkish_insensitive(mcp, query, expect_name, expect_level):
    out = await call(mcp, "search_place", query=query)
    first = out["places"][0]
    assert first["name"] == expect_name and first["level"] == expect_level
    if expect_level == "ilce":
        assert first["province"] == "Hatay"


async def test_search_place_level_filter(mcp):
    out = await call(mcp, "search_place", query="hatay", level="ilce")
    assert all(p["level"] == "ilce" for p in out["places"])


async def test_hatay_2023_mv_golden(mcp):
    r = await call(mcp, "get_results", election="2023-05-14-mv", province="hatay")
    assert r["valid_votes"] == 864_726                       # YSK il PDF'i
    assert r["registered_voters"] == 1_062_886
    assert r["voters_who_voted"] == 883_802
    assert r["turnout_pct"] == 83.15
    assert r["data_label"] == "ham"
    assert r["sources"] and r["snapshot_date"] and r["caveats"]
    parties = {p["name"]: p["votes"] for p in r["parties"]}
    assert parties["AK PARTİ"] == 286_568                    # ham; ilan edilen 290.055 (ittifak dağıtımı)
    assert parties["AK PARTİ"] != 290_055
    assert any("ittifak" in fold(c) for c in r["caveats"])


async def test_hatay_internal_consistency(mcp):
    r = await call(mcp, "get_results", election="2023-05-14-mv", province="Hatay")
    total = (sum(p["votes"] for p in r["parties"])
             + sum(a["votes"] for a in r["alliance_marked_votes_raw"])
             + r["independents_total_votes"])
    assert total == r["valid_votes"]


async def test_turkiye_cb_round1_golden(mcp):
    r = await call(mcp, "get_results", election="2023-05-14-cb")
    cands = {c["name"]: c["votes"] for c in r["candidates"]}
    assert r["valid_votes"] == 54_796_049
    assert cands["RECEP TAYYİP ERDOĞAN"] == 27_133_849
    assert cands["KEMAL KILIÇDAROĞLU"] == 24_595_178
    assert cands["SİNAN OĞAN"] == 2_831_239
    assert cands["MUHARREM İNCE"] == 235_783
    assert r["scope"]["level"] == "turkiye"


async def test_turkiye_cb_round2_golden(mcp):
    r = await call(mcp, "get_results", election="2023-05-28-cb")
    cands = {c["name"]: c["votes"] for c in r["candidates"]}
    assert cands["RECEP TAYYİP ERDOĞAN"] == 27_834_589
    assert cands["KEMAL KILIÇDAROĞLU"] == 25_504_724
    assert r["valid_votes"] == 53_339_313
    assert r["candidates"][0]["pct_of_valid"] == 52.18


async def test_turkiye_mv_parties_named_and_sum(mcp):
    r = await call(mcp, "get_results", election="2023-05-14-mv")
    assert not any("çözümlenemedi" in p["name"] for p in r["parties"])
    total = (sum(p["votes"] for p in r["parties"])
             + sum(a["votes"] for a in r["alliance_marked_votes_raw"]) + r["independents_total_votes"])
    assert total == r["valid_votes"]
    assert any("yurt içi" in c for c in r["caveats"])


async def test_multi_constituency_province_is_summed(mcp):
    r = await call(mcp, "get_results", election="2023-05-14-mv", province="istanbul")
    assert r["valid_votes"] == 3_769_992 + 2_749_298 + 3_556_584   # İstanbul-1/2/3 API satırları
    assert any("seçim çevresine" in c for c in r["caveats"])


async def test_district_resolved_without_province(mcp):
    r = await call(mcp, "get_results", election="2023-05-14-mv", district="iskenderun")
    assert r["scope"]["level"] == "ilce" and r["scope"]["province"] == "Hatay"
    assert r["valid_votes"] > 0


async def test_hatay_districts_sum_to_province(mcp):
    t = await call(mcp, "get_turnout", election="2023-05-14-mv", level="ilce", province="Hatay", top_n=50)
    assert t["rows_total"] == 15 and len(t["rows"]) == 15
    assert sum(r["valid_votes"] for r in t["rows"]) == 864_726
    assert t["scope_total"]["turnout_pct"] == 83.15
    pcts = [r["turnout_pct"] for r in t["rows"]]
    assert pcts == sorted(pcts)                                   # asc varsayılan
    assert "HAM" in t["summary"] and "Hatay" in t["summary"]
    desc = await call(mcp, "get_turnout", election="2023-05-14-mv", level="ilce", province="Hatay",
                      order="desc", top_n=3)
    assert len(desc["rows"]) == 3 and desc["rows"][0]["turnout_pct"] == max(pcts)


async def test_turnout_province_level(mcp):
    t = await call(mcp, "get_turnout", election="2023-05-14-mv", level="il", province="Hatay")
    assert [r["name"] for r in t["rows"]] == ["Hatay"] and t["rows"][0]["turnout_pct"] == 83.15
    allp = await call(mcp, "get_turnout", election="2023-05-14-mv", level="il", top_n=3)
    assert len(allp["rows"]) == 3 and allp["scope"]["level"] == "turkiye_il_siralamasi"


@pytest.mark.parametrize("tool,args,needle", [
    ("get_results", {"election": "1999-01-01-mv"}, "Bilinmeyen seçim"),
    ("get_results", {"election": "2023-05-14-mv", "province": "atlantis"}, "bulunamadı"),
    ("get_results", {"election": "2023-05-14-mv", "province": "Hatay", "district": "yokilce"}, "yok"),
    ("get_results", {"election": "2023-05-14-mv", "vote_basis": "alliance_distributed"}, "bu sürümde yok"),
    ("compare_elections", {"election_a": "2018-06-24-mv", "election_b": "2023-05-14-mv", "party": "yokparti"},
     "bulunamadı"),
    ("compare_elections", {"election_a": "2018-06-24-mv", "election_b": "2023-05-14-mv", "district": "iskenderun",
                           "level": "ilce"}, "level verilmez"),
    ("rank_districts", {"election": "2023-05-14-mv", "party": "chp", "metric": "change_vs"}, "compare_to"),
    ("rank_districts", {"election": "2023-05-14-mv", "metric": "pct"}, "party gerekli"),
    ("prepare_data", {"election": "1900-01-01-mv"}, "Bilinmeyen seçim"),
])
async def test_errors_are_tool_errors(mcp, tool, args, needle):
    with pytest.raises(ToolError, match=needle):
        await call(mcp, tool, **args)


async def test_turkiye_wide_ilce_turnout_when_data_ready(mcp):
    t = await call(mcp, "get_turnout", election="2023-05-14-mv", level="ilce", top_n=100)
    assert t["scope"]["level"] == "turkiye_ilce_siralamasi"
    assert t["rows_total"] == 15 + 15 + 39 + 13                   # fikstürdeki 4 ilin ilçe sayısı
    assert sum(r["valid_votes"] for r in t["rows"] if r["province"] == "Hatay") == 864_726
