"""Test fikstürünü (ysk_fixture.json) YSK API'sinden yeniden üretir. AĞA ÇIKAR; yalnız fikstür yenilenirken çalıştırın.

Kullanım (proje kökünden)::

    .venv/Scripts/python.exe tests/fixtures/uret_fikstur.py <gecici-onbellek-dizini>

Fikstür, gerçek API yanıtlarının en küçük parçasıdır: 4 il (Adana 1, Hatay 31, İstanbul 34 [3 çevre], Şanlıurfa 63),
sıfırdan farklı sütunlar, ilçe satırları yalnız seçili seçimler için. Veri YSK'nındır; yalnız testlerde kullanılır,
pakete girmez.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from turkiye_secim_mcp import ysk  # noqa: E402
from turkiye_secim_mcp.catalog import ELECTIONS  # noqa: E402
from turkiye_secim_mcp.service import SLOT_RE, SUM_FIELDS  # noqa: E402

PROVINCES = (1, 31, 34, 63)
ILCE_ELECTIONS = ("2018-06-24-mv", "2023-05-14-mv", "2018-06-24-cb", "2023-05-14-cb")
IDENT = ("il_ID", "il_ADI", "ilce_ID", "ilce_ADI", "secim_CEVRESI_ID")


def trim(row: dict, keep_slots: set[str] | None) -> dict:
    out = {k: row.get(k) for k in IDENT if k in row}
    for k, v in row.items():
        if (k in SUM_FIELDS or SLOT_RE.match(k)) and isinstance(v, (int, float)) and v:
            if keep_slots is not None and SLOT_RE.match(k) and k not in keep_slots:
                continue
            out[k] = v
    return out


def main(cache_dir: str) -> None:
    client = ysk.YskClient(cache_dir=Path(cache_dir))
    entries: dict[str, object] = {}
    for e in ELECTIONS:
        il_ep = ysk.il_list_ep(e.secim_id, e.secim_turu, 1)
        il_rows = [r for r in client.get(il_ep) if r["il_ID"] in PROVINCES]
        entries[il_ep] = [{k: r[k] for k in ("il_ID", "il_ADI", "secim_CEVRESI_ID")} for r in il_rows]
        # başlıklar: seçilen çevrelerin hepsi
        names: set[str] = set()
        for r in il_rows:
            bep = ysk.baslik_ep(e.secim_id, e.secim_turu, r["il_ID"], r["secim_CEVRESI_ID"])
            rows = [{k: b.get(k) for k in ("column_NAME", "ad", "sira_NO")}
                    for b in client.get(bep) if SLOT_RE.match(b.get("column_NAME", ""))]
            entries[bep] = rows
            names |= {b["column_NAME"] for b in rows if (b.get("sira_NO") or 0) > 0}
        # Türkiye satırları: adı çözümlenemeyen küçük partiler kesilir (fikstürde yalnız 4 il başlığı var)
        tr_ep = ysk.sonuc_ep(e.secim_id, e.secim_turu, yurt_ici_disi=3)
        entries[tr_ep] = [dict(trim(r, names), il_ADI=r["il_ADI"]) for r in client.get(tr_ep)]
        il_all_ep = ysk.sonuc_ep(e.secim_id, e.secim_turu, yurt_ici_disi=1)
        entries[il_all_ep] = [trim(r, names) for r in client.get(il_all_ep) if r.get("il_ID") in PROVINCES]
        if e.id in ILCE_ELECTIONS:
            for il in sorted({r["il_ID"] for r in il_rows}):
                ep = ysk.sonuc_ep(e.secim_id, e.secim_turu, il_id=il)
                entries[ep] = [trim(r, names) for r in client.get(ep) if r.get("ilce_ID")]
    out = {
        "_note": ("YSK Açık Veri API (https://acikveri.ysk.gov.tr/api/) yanıtlarından kesilmiş en küçük parçalar; "
                  "yalnız testler için. Satırlarda yalnız sıfırdan farklı alanlar tutulur; il listeleri 4 ile "
                  "(Adana, Hatay, İstanbul, Şanlıurfa) kısaltıldı; Türkiye satırlarında bu 4 ilin başlıklarıyla "
                  "adlandırılamayan küçük partiler kesildi. Veri YSK'nındır. Üreten: tests/fixtures/uret_fikstur.py"),
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "entries": entries,
    }
    path = Path(__file__).with_name("ysk_fixture.json")
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{path.name}: {path.stat().st_size} bayt, {len(entries)} kayıt, ağ istekleri: {client.network_requests}")


if __name__ == "__main__":
    main(sys.argv[1])
