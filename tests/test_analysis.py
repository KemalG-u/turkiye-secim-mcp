"""compare_elections, rank_districts, get_sources, prepare_data (ağsız, fikstürle).

Fikstürde 4 il var (Adana, Hatay, İstanbul, Şanlıurfa: 82 ilçe); "Türkiye geneli ilçe" burada bu 4 ilin ilçeleridir.
Beklenen değerler iki kaynaktan gelir: (1) get_results'ın aynı fikstürden döndürdüğü sayılar (iç tutarlılık),
(2) elle hesaplanmış farklar (pct = oy / geçerli oy, fark = B eksi A, puan).
"""

from __future__ import annotations

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from turkiye_secim_mcp.textutil import fold

A, B = "2018-06-24-mv", "2023-05-14-mv"


async def call(mcp, name, **args):
    async with Client(mcp) as client:
        result = await client.call_tool(name, args)
    return result.structured_content if result.structured_content is not None else result.data


def cell(unit: dict, key: str) -> dict:
    return next(c for c in unit["parties"] if fold(c["name"]) == fold(key))


# ---------------------------------------------------------------- compare_elections
async def test_compare_hatay_matches_get_results_and_arithmetic(mcp):
    c = await call(mcp, "compare_elections", election_a=A, election_b=B, province="Hatay", party="ak parti")
    a = await call(mcp, "get_results", election=A, province="Hatay")
    b = await call(mcp, "get_results", election=B, province="Hatay")
    cp = cell(c["unit"], "AK PARTİ")
    va = next(p["votes"] for p in a["parties"] if p["name"] == "AK PARTİ")
    vb = next(p["votes"] for p in b["parties"] if p["name"] == "AK PARTİ")
    assert (cp["votes_a"], cp["votes_b"]) == (va, vb) and vb == 286_568           # 2023 ham, altın (HATAY.pdf)
    assert cp["delta_votes"] == vb - va
    assert cp["delta_pp"] == round(100 * vb / b["valid_votes"] - 100 * va / a["valid_votes"], 2)
    assert c["unit"]["turnout_b"] == 83.15                                       # 2023 Hatay katılım, YSK PDF
    assert c["unit"]["turnout_delta_pp"] == round(c["unit"]["turnout_b"] - c["unit"]["turnout_a"], 2)
    assert c["data_label"] == "ham" and c["sources"] and c["snapshot_date"] and c["caveats"]
    assert "puan" in c["summary"]


async def test_compare_turkiye_all_parties_and_lineage(mcp):
    c = await call(mcp, "compare_elections", election_a=A, election_b=B)
    assert c["scope"]["level"] == "turkiye"
    names_a = {p["name_a"] for p in c["unit"]["parties"] if p["name_a"]}
    names_b = {p["name_b"] for p in c["unit"]["parties"] if p["name_b"]}
    assert {"AK PARTİ", "CHP", "HDP"} <= names_a and "YEŞİL SOL PARTİ" in names_b
    hdp = cell(c["unit"], "HDP")
    assert hdp["votes_b"] is None and hdp["delta_pp"] is None            # 2023'te HDP adıyla yok: uydurma eşleme yok
    ysp = cell(c["unit"], "YEŞİL SOL PARTİ")
    assert ysp["votes_a"] is None
    note = c["lineage"][0]                                               # kaynaklı not, oylar BİRLEŞTİRİLMEDİ
    assert note["relation"] == "liste_devami" and note["merged_into_comparison"] is False
    assert note["successor_votes_b"] == ysp["votes_b"] and note["sources"]


async def test_compare_party_alias_for_ysp(mcp):
    c = await call(mcp, "compare_elections", election_a=B, election_b=B, party="yesiller ve sol gelecek partisi")
    assert c["unit"]["parties"][0]["name"] == "YEŞİL SOL PARTİ"           # kaynaklı ad eşlemesi (karar.md §3.5-2)


async def test_compare_district_iskenderun(mcp):
    c = await call(mcp, "compare_elections", election_a=A, election_b=B, district="iskenderun", party="chp")
    assert c["scope"]["level"] == "ilce" and c["scope"]["province"] == "Hatay"
    a = await call(mcp, "get_results", election=A, district="iskenderun")
    b = await call(mcp, "get_results", election=B, district="iskenderun")
    chp = cell(c["unit"], "CHP")
    assert chp["votes_a"] == next(p["votes"] for p in a["parties"] if p["name"] == "CHP")
    assert chp["votes_b"] == next(p["votes"] for p in b["parties"] if p["name"] == "CHP")


async def test_compare_ilce_table_sorted_and_sums_to_province(mcp):
    c = await call(mcp, "compare_elections", election_a=A, election_b=B, province="Hatay", level="ilce",
                   party="CHP", top_n=50)
    assert c["rows_total"] == 15 and len(c["rows"]) == 15 and c["unmatched"]["only_in_a"] == 0
    deltas = [r["delta_pp"] for r in c["rows"]]
    assert deltas == sorted(deltas, reverse=True) and c["sorted_by"] == "delta_pp"
    b = await call(mcp, "get_results", election=B, province="Hatay")
    assert sum(r["votes_b"] for r in c["rows"]) == next(p["votes"] for p in b["parties"] if p["name"] == "CHP")
    asc = await call(mcp, "compare_elections", election_a=A, election_b=B, province="Hatay", level="ilce",
                     party="CHP", order="asc", top_n=1)
    assert asc["rows"][0]["delta_pp"] == min(deltas)


async def test_compare_il_table_without_party_sorts_by_turnout_change(mcp):
    c = await call(mcp, "compare_elections", election_a=A, election_b=B, level="il", top_n=10)
    assert c["rows_total"] == 4 and c["sorted_by"] == "turnout_delta_pp"
    assert {r["name"] for r in c["rows"]} == {"Adana", "Hatay", "İstanbul", "Şanlıurfa"}


async def test_compare_turkiye_ilce_table_and_hdp_lineage(mcp):
    c = await call(mcp, "compare_elections", election_a=A, election_b=B, level="ilce", party="hdp", top_n=3)
    assert c["rows_total"] == 82 and all(r["delta_pp"] is None for r in c["rows"])
    assert c["lineage"] and "hesaplanamadı" in c["summary"]


async def test_compare_cb_candidates_by_name(mcp):
    c = await call(mcp, "compare_elections", election_a="2018-06-24-cb", election_b="2023-05-14-cb",
                   province="Hatay", party="erdogan")
    erd = c["unit"]["parties"][0]
    assert erd["name"] == "RECEP TAYYİP ERDOĞAN" and erd["votes_a"] and erd["votes_b"]


async def test_compare_different_kinds_warns(mcp):
    c = await call(mcp, "compare_elections", election_a="2018-06-24-mv", election_b="2018-06-24-cb")
    assert any("farklı türde" in x for x in c["caveats"])


async def test_compare_needs_ilce_data_for_both_elections(mcp, offline_client, service):
    from turkiye_secim_mcp.catalog import get_election
    for p in service.provinces(get_election(A))[:1]:
        offline_client._path(service._ilce_ep(get_election(A), p)).unlink()
    with pytest.raises(ToolError, match="hazirla"):
        await call(mcp, "compare_elections", election_a=A, election_b=B, level="ilce", party="chp")
    ok = await call(mcp, "compare_elections", election_a=A, election_b=B, province="Hatay", level="ilce",
                    party="chp")                                           # tek il hâlâ çalışır
    assert ok["rows_total"] == 15


# ---------------------------------------------------------------- rank_districts
async def test_rank_hatay_pct_is_sorted_and_ranked(mcp):
    r = await call(mcp, "rank_districts", election=B, party="CHP", province="Hatay", top_n=15)
    pcts = [x["pct"] for x in r["rows"]]
    assert pcts == sorted(pcts, reverse=True) and [x["rank"] for x in r["rows"]] == list(range(1, 16))
    assert r["rows"][0]["name"] == "Samandağ" and r["party"] == "CHP"
    top1 = await call(mcp, "rank_districts", election=B, party="CHP", province="Hatay", order="asc", top_n=1)
    assert top1["rows"][0]["pct"] == min(pcts)


async def test_rank_turkiye_wide_turnout_and_votes(mcp):
    t = await call(mcp, "rank_districts", election=B, metric="turnout", order="asc", top_n=3)
    assert t["scope"]["level"] == "turkiye_ilce_siralamasi" and t["rows_total"] == 82
    assert t["rows"][0]["turnout_pct"] == min(x["turnout_pct"] for x in
                                              (await call(mcp, "rank_districts", election=B, metric="turnout",
                                                          top_n=100))["rows"])
    v = await call(mcp, "rank_districts", election=B, party="AK PARTİ", metric="votes", top_n=2)
    assert v["rows"][0]["votes"] >= v["rows"][1]["votes"] and v["rows"][0]["province"] == "İstanbul"


async def test_rank_change_vs(mcp):
    r = await call(mcp, "rank_districts", election=B, party="chp", metric="change_vs", compare_to=A, top_n=82)
    assert r["rows_total"] == 82 and r["unmatched"]["only_in_a"] == 0
    row = r["rows"][0]
    # delta_pp yuvarlanmamış oranlardan hesaplanır; yuvarlanmış iki yüzdenin farkından en çok 0,01 sapabilir
    assert abs(row["delta_pp"] - (row["pct"] - row["pct_other"])) <= 0.011
    assert row["delta_votes"] == row["votes"] - row["votes_other"]
    deltas = [x["delta_pp"] for x in r["rows"]]
    assert deltas == sorted(deltas, reverse=True)


# ---------------------------------------------------------------- get_sources / prepare_data
async def test_get_sources(mcp):
    s = await call(mcp, "get_sources")
    assert s["data_owner"].startswith("Yüksek Seçim Kurulu") and s["data_label"] == "ham"
    assert "lisans" in s["license_note"].lower() and "MIT" in s["license_detail"]
    assert "HAM" in s["raw_vs_official"] and "Resmî Gazete" in s["raw_vs_official"]
    assert len(s["elections"]) == 16 and s["party_lineage"] and s["party_lineage"][0]["sources"]
    e = {x["id"]: x for x in s["elections"]}
    assert e["2011-06-12-mv"]["official_reference"].startswith("YSK Kararı No 1070")
    assert "getSecimSandikSonucList" in e[B]["endpoints_used"] and e[B]["cached_responses"] > 5
    assert e[B]["first_downloaded"] and e[B]["ilce_data"]["ready"] is True
    assert e["2015-06-07-mv"]["ilce_data"]["ready"] is False                # fikstürde ilçe verisi yok
    assert all(x["official_reference"] for x in s["elections"])             # her seçimin resmî kaynağı yazılı
    assert s["politeness"]["min_interval_seconds"] >= 0.5 and s["politeness"]["timeout_seconds"] == 15


async def test_prepare_data_status_and_already_ready(mcp):
    st = await call(mcp, "prepare_data")
    ready = {x["id"] for x in st["status"] if x["ready"]}
    assert ready == {"2018-06-24-mv", "2018-06-24-cb", "2023-05-14-mv", "2023-05-14-cb", "2010-09-12-hy",
                     "2017-04-16-hy", "2019-03-31-byk", "2019-03-31-bld", "2019-06-23-byk", "2024-03-31-byk",
                     "2024-03-31-bld"}
    done = await call(mcp, "prepare_data", election=B)
    assert done["complete"] is True and done["requests_made"] == 0 and "Hazır" in done["message"]
