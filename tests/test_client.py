"""YSK istemcisi: önbellek, kullanıcı kimliği, hız sınırı, bot kısıtında durma (ağsız, sahte urlopen)."""

from __future__ import annotations

import io
import json
import time
import urllib.error

import pytest

from turkiye_secim_mcp import ysk
from turkiye_secim_mcp.catalog import get_election
from turkiye_secim_mcp.service import DataNotReadyError, SecimService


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
    assert calls[0][1] == "turkiye-secim-mcp/0.1.0 (+https://github.com/KemalG-u/turkiye-secim-mcp)"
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


def test_missing_ilce_data_gives_plain_message_and_no_network(offline_client):
    """Bir ilin ilçe verisi yoksa: ağa çıkılmaz, kullanıcıya ne olduğu ve ne kadar süreceği sade söylenir."""
    svc = SecimService(offline_client)
    el = get_election("2023-05-14-mv")
    from turkiye_secim_mcp.catalog import ELECTIONS
    for other in ELECTIONS:                                   # yer dizini başka hazır seçime düşmesin
        if svc.ilce_ready(other, fetch=False):
            offline_client._path(svc._ilce_ep(other, svc.provinces(other)[0])).unlink()
    assert svc.ilce_ready(el) is False
    assert svc.ilce_progress(el) == (3, 4)                    # 4 il, biri eksik
    with pytest.raises(DataNotReadyError) as err:
        svc.search_place("iskenderun", level="ilce")
    msg = str(err.value)
    assert "3/4" in msg and "--hazirla" in msg and "prepare_data" in msg and "sn" in msg
    assert offline_client.network_requests == 0


def test_prepare_is_resumable_and_budgeted(offline_client):
    svc = SecimService(offline_client)
    el = get_election("2023-05-14-mv")
    for p in svc.provinces(el)[:2]:
        offline_client._path(svc._ilce_ep(el, p)).unlink()
    r = svc.prepare(el, max_seconds=-1)                       # bütçe bitmiş: ağa çıkmadan kısmi dönmeli
    assert r["complete"] is False and r["ilce_done"] == 2 and r["ilce_total"] == 4
    assert "yeniden çağırın" in r["message"] and offline_client.network_requests == 0


class FakeYsk:
    """YSK yerine fikstürden cevap veren sahte urlopen; kaç istek atıldığını sayar."""

    def __init__(self, entries):
        self.entries = entries
        self.urls: list[str] = []

    def __call__(self, req, timeout):
        self.urls.append(req.full_url)
        ep = req.full_url[len(ysk.BASE_URL):]
        return FakeResponse(json.dumps(self.entries[ep], ensure_ascii=False).encode("utf-8"))


def test_prepare_downloads_everything_once_then_zero_requests(tmp_path, monkeypatch):
    """Boş önbellek: hazırlık bir seferde biter, ilerleme bildirir; ikinci hazırlık ve sorgular 0 istek atar."""
    import pathlib
    entries = json.loads((pathlib.Path(__file__).parent / "fixtures" / "ysk_fixture.json")
                         .read_text(encoding="utf-8"))["entries"]
    fake = FakeYsk(entries)
    monkeypatch.setattr(ysk.urllib.request, "urlopen", fake)
    client = ysk.YskClient(cache_dir=tmp_path / "bos", min_interval=0)
    svc = SecimService(client)
    el = get_election("2023-05-14-mv")
    seen = []
    r = svc.prepare(el, progress=lambda d, t, label: seen.append((d, t)))
    assert r["complete"] is True and (r["ilce_done"], r["ilce_total"]) == (4, 4)
    assert seen[0] == (0, 1) and seen[-1] == (4, 4)           # ilerleme mesajı
    n = client.network_requests
    assert n == len(fake.urls) == r["requests_made"]
    assert len(set(fake.urls)) == n                           # aynı uç iki kez istenmedi
    import re
    ilce_calls = [u for u in fake.urls if "getSecimSandikSonucList" in u and re.search(r"ilId=\d+&", u)]
    assert len(ilce_calls) == 4                               # 4 il = 4 ilçe isteği (il başına tek)
    svc.prepare(el)
    svc.get_turnout("2023-05-14-mv", level="ilce", top_n=50)  # Türkiye geneli ilçe: ağsız
    svc.search_place("iskenderun", level="ilce")
    assert client.network_requests == n                       # hazırlıktan sonra sıfır istek
