"""Test düzeneği: fikstür yanıtları önbelleğe yazılır, istemci çevrimdışı çalışır (ağa çıkmaz)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from turkiye_secim_mcp.server import create_server
from turkiye_secim_mcp.service import SecimService
from turkiye_secim_mcp.ysk import YskClient

FIXTURE = Path(__file__).parent / "fixtures" / "ysk_fixture.json"


def pytest_collection_modifyitems(config, items):
    if os.environ.get("TURKIYE_SECIM_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="canlı YSK testi kapalı; TURKIYE_SECIM_LIVE=1 ile açın")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def offline_client(tmp_path) -> YskClient:
    client = YskClient(cache_dir=tmp_path / "cache", offline=True)
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for endpoint, rows in data["entries"].items():
        path = client._path(endpoint)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"endpoint": endpoint, "retrieved_at": data["retrieved_at"], "data": rows},
                                   ensure_ascii=False), encoding="utf-8")
    return client


@pytest.fixture
def service(offline_client) -> SecimService:
    return SecimService(offline_client)


@pytest.fixture
def mcp(service):
    return create_server(service)
