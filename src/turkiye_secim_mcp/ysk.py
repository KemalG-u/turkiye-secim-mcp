"""YSK Açık Veri Portalı API istemcisi (yalnız standart kütüphane).

Kural seti (karar.md §3.1, §5.3):
- Yalnız ``acikveri.ysk.gov.tr/api/`` uçları; sonuc.ysk.gov.tr (CAPTCHA) kullanılmaz.
- İstekler arasında en az 0,5 sn, tek bağlantı sırası (kilitli), 15 sn zaman aşımı.
- Her yanıt kullanıcı önbellek dizinine yazılır; aynı istek ikinci kez YSK'ya gitmez.
- Veri pakete gömülmez: ilk kullanımda indirilir.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__

BASE_URL = "https://acikveri.ysk.gov.tr/api/"
USER_AGENT = f"turkiye-secim-mcp/{__version__} (+https://github.com/KemalG-u/turkiye-secim-mcp)"
MIN_INTERVAL = 0.5  # sn, YSK'ya nazik ol
TIMEOUT = 15  # sn, her HTTP isteği
MAX_ATTEMPTS = 3

ENV_CACHE_DIR = "TURKIYE_SECIM_CACHE_DIR"


class YskError(RuntimeError):
    """YSK API'sinden veri alınamadı."""


def default_cache_dir() -> Path:
    """Kullanıcı önbellek dizini (platformdirs benzeri, bağımlılıksız)."""
    override = os.environ.get(ENV_CACHE_DIR)
    if override:
        return Path(override)
    if sys.platform == "win32":
        root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(root) / "turkiye-secim-mcp" / "Cache"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "turkiye-secim-mcp"
    root = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(root) / "turkiye-secim-mcp"


class YskClient:
    """Önbellekli, hız sınırlı, tek iş parçacıklı sıra ile YSK API istemcisi."""

    def __init__(self, cache_dir: Path | None = None, min_interval: float = MIN_INTERVAL,
                 timeout: float = TIMEOUT, offline: bool = False) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir else default_cache_dir()
        self.min_interval = min_interval
        self.timeout = timeout
        self.offline = offline  # True ise ağa hiç çıkılmaz (testler)
        self.network_requests = 0  # bu oturumda YSK'ya atılan istek sayısı (yeniden denemeler dahil)
        self._last = 0.0
        self._lock = threading.Lock()

    # -- önbellek ---------------------------------------------------------
    def _path(self, endpoint: str) -> Path:
        digest = hashlib.sha256(endpoint.encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / "ysk" / f"{digest}.json"

    def cached(self, endpoint: str) -> bool:
        return self._path(endpoint).exists()

    # -- ağ ---------------------------------------------------------------
    def get(self, endpoint: str) -> Any:
        """``endpoint`` (ör. ``getIlList?secimId=..``) için JSON döndür; önce önbellek."""
        path = self._path(endpoint)
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))["data"]
        if self.offline:
            raise YskError(f"çevrimdışı mod, önbellekte yok: {endpoint}")
        data, retrieved = self._fetch(endpoint)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_text(json.dumps({"endpoint": endpoint, "retrieved_at": retrieved, "data": data},
                                  ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        return data

    def cache_index(self) -> list[tuple[str, str | None]]:
        """Önbellekteki her kayıt için (endpoint, retrieved_at); yalnız dosya başı okunur (hızlı)."""
        out: list[tuple[str, str | None]] = []
        folder = self.cache_dir / "ysk"
        if not folder.exists():
            return out
        for f in folder.glob("*.json"):
            try:
                with f.open("rb") as fh:
                    head = fh.read(900).decode("utf-8", "ignore")
            except OSError:
                continue
            ep = re.search(r'"endpoint": "([^"]*)"', head)
            ts = re.search(r'"retrieved_at": "([^"]*)"', head)
            if ep:
                out.append((ep.group(1), ts.group(1) if ts else None))
        return out

    def retrieved_at(self, endpoint: str) -> str | None:
        path = self._path(endpoint)
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8")).get("retrieved_at")
        return None

    def _fetch(self, endpoint: str) -> tuple[Any, str]:
        url = BASE_URL + endpoint
        req = urllib.request.Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Referer": "https://acikveri.ysk.gov.tr/",
        })
        last_err: Exception | None = None
        for attempt in range(MAX_ATTEMPTS):
            with self._lock:
                wait = self.min_interval - (time.monotonic() - self._last)
                if wait > 0:
                    time.sleep(wait)
                self.network_requests += 1
                try:
                    with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                        raw = resp.read()
                    self._last = time.monotonic()
                    data = json.loads(raw.decode("utf-8"))
                    return data, datetime.now(timezone.utc).isoformat(timespec="seconds")
                except urllib.error.HTTPError as e:
                    self._last = time.monotonic()
                    last_err = e
                    if e.code in (403, 429):  # bot kısıtı: aşma, dur
                        raise YskError(f"YSK {e.code} döndürdü (kısıt); denenmedi: {url}") from e
                except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError, OSError) as e:
                    self._last = time.monotonic()
                    last_err = e
            time.sleep(2 * (attempt + 1))
        raise YskError(f"YSK isteği başarısız ({MAX_ATTEMPTS} deneme): {url}: {last_err!r}")


# -- uç nokta kalıpları (karar.md §3.1; kalıplar herkese açık portal arka ucundan) ----

def il_list_ep(secim_id: int, secim_turu: int, yurt_ici_disi: int = 1) -> str:
    return (f"getIlList?secimId={secim_id}&secimTuru={secim_turu}"
            f"&sandikTuru=&yurtIciDisi={yurt_ici_disi}")


def ilce_list_ep(secim_id: int, secim_turu: int, il_id: int, cevre_id: int | str) -> str:
    return (f"getIlceListWithSecim?secimId={secim_id}&secimTuru={secim_turu}&ilId={il_id}"
            f"&secimCevresiId={cevre_id}&sandikTuru=0&yurtIciDisi=1")


def sonuc_ep(secim_id: int, secim_turu: int, il_id: int | str = "", ilce_id: int | str = "",
             belde_id: int | str = "", cevre_id: int | str = "", yurt_ici_disi: int = 1) -> str:
    return (f"getSecimSandikSonucList?secimId={secim_id}&secimTuru={secim_turu}&ilId={il_id}"
            f"&ilceId={ilce_id}&beldeId={belde_id}&birimId=&muhtarlikId=&cezaeviId=&sandikTuru="
            f"&sandikNoIlk=&sandikNoSon=&ulkeId=&disTemsilcilikId=&gumrukId="
            f"&yurtIciDisi={yurt_ici_disi}&sandikRumuzIlk=&sandikRumuzSon="
            f"&secimCevresiId={cevre_id}&sandikId=&sorguTuru=")


def baslik_ep(secim_id: int, secim_turu: int, il_id: int | str, cevre_id: int | str) -> str:
    return (f"getSandikSecimSonucBaslikList?secimId={secim_id}&secimCevresiId={cevre_id}"
            f"&ilId={il_id}&bagimsiz=1&secimTuru={secim_turu}&yurtIciDisi=1")
