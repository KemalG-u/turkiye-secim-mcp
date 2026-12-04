"""Komut satırı: --durum, --hazirla (ağsız yollar)."""

from __future__ import annotations

import pytest

from turkiye_secim_mcp import ysk
from turkiye_secim_mcp.server import main


def test_durum_on_empty_cache_makes_no_request(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(ysk.ENV_CACHE_DIR, str(tmp_path / "bos"))

    def boom(*a, **k):
        raise AssertionError("--durum ağa çıkmamalı")

    monkeypatch.setattr(ysk.urllib.request, "urlopen", boom)
    with pytest.raises(SystemExit) as e:
        main(["--durum"])
    out = capsys.readouterr().out
    assert e.value.code == 0 and "Önbellek" in out and "2023-05-14-mv" in out and "0/0 il" in out


def test_hazirla_unknown_election_exits_2(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(ysk.ENV_CACHE_DIR, str(tmp_path / "bos"))
    with pytest.raises(SystemExit) as e:
        main(["--hazirla", "1900-01-01-mv"])
    assert e.value.code == 2 and "Bilinmeyen seçim" in capsys.readouterr().err
