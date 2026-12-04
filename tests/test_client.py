"""YSK istemcisi: önbellek, kullanıcı kimliği, hız sınırı, bot kısıtında durma (ağsız, sahte urlopen)."""

from __future__ import annotations

import io
import json
import time
import urllib.error

import pytest

from turkiye_secim_mcp import ysk
from turkiye_secim_mcp.service import SecimService


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_cache_hit_user_agent_and_spacing(tmp_path, monkeypatch):
    calls = []

    def fake_urlopen(req, timeout):
        calls.append((req.full_url, req.get_header("User-agent"), timeout, time.monotonic()))
        return FakeResponse(json.dumps([{"ok": len(calls)}]).encode())

    monkeypatch.setattr(ysk.urllib.request, "urlopen", fake_urlopen)
    c = ysk.YskClient(cache_dir=tmp_path, min_interval=0.5)
    assert c.get("getIlList?a=1") == [{"ok": 1}]
    assert c.get("getIlList?a=1") == [{"ok": 1}]          # önbellekten, ağa çıkmaz
    c.get("getIlList?a=2")
    assert c.network_requests == 2 and len(calls) == 2
    assert calls[0][1] == "turkiye-secim-mcp/0.1 (+github)"
    assert calls[0][2] == 15                               # her HTTP isteğine 15 sn zaman aşımı
    assert calls[1][3] - calls[0][3] >= 0.5                # istekler arası >= 0,5 sn
    assert calls[0][0].startswith("https://acikveri.ysk.gov.tr/api/")
    assert c.retrieved_at("getIlList?a=1")


def test_bot_block_is_not_retried(tmp_path, monkeypatch):
    n = []

    def fake_urlopen(req, timeout):
        n.append(1)
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(ysk.urllib.request, "urlopen", fake_urlopen)
    c = ysk.YskClient(cache_dir=tmp_path, min_interval=0)
    with pytest.raises(ysk.YskError, match="403"):
        c.get("x")
    assert len(n) == 1                                    # 403'te dur, aşmaya çalışma


def test_offline_never_touches_network(tmp_path):
    c = ysk.YskClient(cache_dir=tmp_path, offline=True)
    with pytest.raises(ysk.YskError, match="çevrimdışı"):
        c.get("getIlList?zz=1")
    assert c.network_requests == 0


def test_cache_dir_override(monkeypatch, tmp_path):
    monkeypatch.setenv(ysk.ENV_CACHE_DIR, str(tmp_path / "x"))
    assert ysk.default_cache_dir() == tmp_path / "x"


def test_place_index_is_partial_when_budget_is_spent(offline_client, tmp_path):
    svc = SecimService(offline_client)
    # bir ilçe listesini önbellekten sil: bütçe 0 iken ağa çıkmadan atlanmalı
    from turkiye_secim_mcp.catalog import get_election
    el = get_election("2023-05-14-mv")
    prov = svc.provinces(el)[0]
    ep = ysk.ilce_list_ep(el.secim_id, el.secim_turu, prov["il_id"], prov["cevre_ids"][0])
    offline_client._path(ep).unlink()
    entries, complete, done, total = svc.place_index(budget_seconds=-1)
    assert complete is False and done == total - 1
    assert offline_client.network_requests == 0
