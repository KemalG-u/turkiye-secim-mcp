"""Canlı duman testi: gerçek YSK API'sine az sayıda istek atar. Varsayılan KAPALI.

Açmak için: TURKIYE_SECIM_LIVE=1 pytest -m live -s
"""

import pytest

from turkiye_secim_mcp.service import SecimService
from turkiye_secim_mcp.ysk import YskClient

pytestmark = pytest.mark.live


def test_live_hatay_golden(tmp_path):
    client = YskClient(cache_dir=tmp_path / "live-cache")
    svc = SecimService(client)
    r = svc.get_results("2023-05-14-mv", province="Hatay")
    print(f"canlı YSK istek sayısı (sonuç): {client.network_requests}")
    assert r["valid_votes"] == 864_726
    assert r["turnout_pct"] == 83.15
    t = svc.get_turnout("2023-05-14-mv", level="ilce", province="Hatay", top_n=50)
    print(f"canlı YSK istek sayısı (toplam): {client.network_requests}")
    assert sum(x["valid_votes"] for x in t["rows"]) == 864_726
    assert client.network_requests <= 8
    from turkiye_secim_mcp.analysis import Analysis
    c = Analysis(svc).compare_elections("2018-06-24-mv", "2023-05-14-mv", province="Hatay", party="chp")
    print(f"canlı YSK istek sayısı (karşılaştırma dahil): {client.network_requests}")
    assert c["unit"]["turnout_b"] == 83.15                       # YSK Hatay PDF
    assert c["unit"]["parties"][0]["votes_b"] == 244_964         # karar.md §3.5-1: Hatay 2023 CHP ham (canlı doğrulandı)
    assert client.network_requests <= 20


def test_live_referendum_and_local_golden(tmp_path):
    """Dilim 3: halkoylaması ve yerel seçimin resmî ilanla tutan sayıları, birkaç istekle."""
    client = YskClient(cache_dir=tmp_path / "live-cache3")
    svc = SecimService(client)
    r = svc.get_results("2017-04-16-hy")                       # YSK Kararı 663 (RG 27/04/2017)
    assert {c["name"]: c["votes"] for c in r["choices"]} == {"EVET": 25_157_463, "HAYIR": 23_779_141}
    assert r["valid_votes"] == 48_936_604
    r = svc.get_results("2019-06-23-byk")                      # YSK kesin sonuç eki EK-1
    assert r["valid_votes"] == 8_746_566 and r["parties"][0]["name"] == "CHP" and r["parties"][0]["votes"] == 4_742_082
    r = svc.get_results("2024-03-31-byk", province="İstanbul")  # basın aktarımı (YSK kesin)
    assert {p["name"]: p["votes"] for p in r["parties"]}["CHP"] == 4_438_727
    print(f"canlı YSK istek sayısı (dilim 3): {client.network_requests}")
    assert client.network_requests <= 15
