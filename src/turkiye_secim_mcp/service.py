"""İş mantığı: YSK satırlarını araç yanıtlarına çevirir. MCP/FastMCP'den bağımsızdır.

Tüm sayılar YSK Açık Veri API'sinin HAM satırlarıdır. İttifak işaretli oylar partilere
dağıtılmaz (karar.md §3.5-1); düzeltme uydurulmaz.
"""

from __future__ import annotations

import re
import time
from datetime import date
from typing import Any

from . import ysk
from .catalog import ELECTION_CAVEATS, ELECTIONS, KIND_HOY, KIND_MV, Election, get_election
from .textutil import fold, title_tr

PORTAL_URL = "https://acikveri.ysk.gov.tr/"
SLOT_RE = re.compile(r"^(parti|ittifak|bagimsiz)(\d+)_ALDIGI_OY$")
SUM_FIELDS = ("secmen_SAYISI", "oy_KULLANAN_SECMEN_SAYISI", "gecerli_OY_TOPLAMI",
              "gecersiz_OY_TOPLAMI", "bagimsiz_TOPLAM_OY")
# Yer dizini (ilçe adları) için sabit başvuru seçimi: 2023 milletvekili
PLACE_ELECTION = "2023-05-14-mv"
# Tahmini istek süresi (0,5 sn zorunlu aralık + ağ gecikmesi); yalnız kullanıcıya süre söylemek için.
SECONDS_PER_REQUEST = 1.2  # ölçüm: 91 istek / 104,5 sn

DATA_LABEL = "ham"
DATA_LABEL_TEXT = ("HAM: YSK Açık Veri API'sinin sandık toplamlarından doğrudan okundu; "
                   "resmî ilan edilen kesin sonuç yerine geçmez.")
LICENSE_NOTE = ("Veri YSK'nındır; bu paket veri içermez, kullanıcının makinesine ilk kullanımda indirir. "
                "YSK için açık lisans metni bulunamadı; kaynak gösterin.")


class PlaceError(ValueError):
    """Yer adı çözülemedi ya da belirsiz."""


class UnsupportedError(ValueError):
    """İstenen birleşim bu sürümde yok."""


class DataNotReadyError(ValueError):
    """İlçe verisi bu bilgisayara henüz indirilmedi; kullanıcıya ne yapacağı söylenir."""


def _num(row: dict, key: str) -> int:
    v = row.get(key)
    return int(v) if isinstance(v, (int, float)) else 0


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


def _pct(part: float, whole: float) -> float | None:
    return round(100.0 * part / whole, 2) if whole else None


def sum_rows(rows: list[dict]) -> dict:
    out: dict[str, int] = {}
    for r in rows:
        for k, v in r.items():
            if (k in SUM_FIELDS or SLOT_RE.match(k)) and isinstance(v, (int, float)):
                out[k] = out.get(k, 0) + int(v)
    return out


def _did(row: dict) -> int:
    """Birim kimliği: belde satırında belde_ID, değilse ilce_ID (yerelde bir ilçenin birden çok satırı olur)."""
    return row.get("belde_ID") or row["ilce_ID"]


def _base_il_name(name: str) -> str:
    """'İSTANBUL-1' -> 'İSTANBUL' (çok çevreli iller)."""
    return re.sub(r"-\d+$", "", name or "").strip()


class SecimService:
    def __init__(self, client: ysk.YskClient | None = None) -> None:
        self.client = client or ysk.YskClient()
        self._ilce_memo: dict[str, list[dict]] = {}
        self._names_memo: dict[str, tuple[dict[str, str], list[str]]] = {}

    # ------------------------------------------------------------------ katalog
    def list_elections(self, kind: str | None = None, year_from: int | None = None,
                       year_to: int | None = None) -> list[dict]:
        out = []
        for e in ELECTIONS:
            year = int(e.date[:4])
            if kind and e.kind != kind:
                continue
            if year_from and year < year_from:
                continue
            if year_to and year > year_to:
                continue
            out.append(e.public())
        return out

    # ------------------------------------------------------------------ iller
    def _il_list(self, e: Election) -> tuple[list[dict], str]:
        ep = ysk.il_list_ep(e.secim_id, e.secim_turu, 1)
        rows = self.client.get(ep)
        return rows, ep

    def provinces(self, e: Election) -> list[dict]:
        """İl listesi: {il_id, name, cevre_ids}; çok çevreli iller tek kayıtta toplanır."""
        rows, _ = self._il_list(e)
        by_id: dict[int, dict] = {}
        for r in rows:
            il = by_id.setdefault(r["il_ID"], {"il_id": r["il_ID"], "name": _base_il_name(r["il_ADI"]),
                                               "cevre_ids": []})
            il["cevre_ids"].append(r.get("secim_CEVRESI_ID", 0))  # belediye başkanlığında çevre yok (0)
        return sorted(by_id.values(), key=lambda x: x["il_id"])

    def resolve_province(self, e: Election, text: str) -> dict:
        key = fold(text)
        provs = self.provinces(e)
        if key.isdigit():
            for p in provs:
                if p["il_id"] == int(key):
                    return p
        if key.startswith("il:") and key[3:].isdigit():
            return self.resolve_province(e, key[3:])
        exact = [p for p in provs if fold(p["name"]) == key]
        if exact:
            return exact[0]
        part = [p for p in provs if key and key in fold(p["name"])]
        if len(part) == 1:
            return part[0]
        if len(part) > 1:
            raise PlaceError(f"'{text}' birden çok ile uyuyor: {', '.join(title_tr(p['name']) for p in part)}")
        raise PlaceError(f"İl bulunamadı: '{text}'. search_place ile arayın.")

    # ------------------------------------------------------------------ başlık
    def _baslik(self, e: Election, il_id: int, cevre_id: int) -> tuple[dict[str, str], str]:
        ep = ysk.baslik_ep(e.secim_id, e.secim_turu, il_id, cevre_id)
        names: dict[str, str] = {}
        for b in self.client.get(ep):
            col = b.get("column_NAME", "")
            if SLOT_RE.match(col) and col not in names and (b.get("sira_NO") or 0) > 0:
                names[col] = b["ad"]
        return names, ep

    def slot_names(self, e: Election, agg: dict, prefer: list[tuple[int, int]] | None = None,
                   max_extra: int = 12) -> tuple[dict[str, str], list[str]]:
        """slot (column_NAME) -> ad. YSK başlığı yalnız o çevrede yarışan partileri listeler; slot numarası
        ise çevreler arasında sabittir. Oyu olan her slot adlandırılana dek (önce ilgili çevre, sonra
        İstanbul-1, sonra diğerleri) başlıklar birleştirilir. Cumhurbaşkanı adayları bagimsizN slotlarındadır;
        MV'de bağımsız slotları çevreye özel olduğundan kullanılmaz."""
        rows, _ = self._il_list(e)
        if e.local:  # yerelde başlıklar il başına gelir; küçük partiler birkaç ilde yarışır
            max_extra = max(max_extra, 29)
        order: list[tuple[int, int]] = list(prefer or [])
        order += [(r["il_ID"], r.get("secim_CEVRESI_ID", 0)) for r in rows if r["il_ID"] == 34][:1]
        order += [(r["il_ID"], r.get("secim_CEVRESI_ID", 0)) for r in rows]
        if e.candidate_style:  # adaylar/seçenekler her çevrede aynı: tek, sabit başlık isteği
            order = order[-len(rows):][:1]
        seen: set[tuple[int, int]] = set()
        names: dict[str, str] = {}
        used: list[str] = []
        for il_id, cevre in order:
            if (il_id, cevre) in seen:
                continue
            seen.add((il_id, cevre))
            if len(seen) > max_extra + 1:
                break
            got, ep = self._baslik(e, il_id, cevre)
            used.append(ep)
            for col, ad in got.items():
                names.setdefault(col, ad)
            if e.candidate_style:
                break  # adaylar/seçenekler her çevrede aynı
            # yerelde çok küçük slotlar için bütün illeri gezme: geçerli oyun on binde birinin altı beklenmez
            floor = _num(agg, "gecerli_OY_TOPLAMI") * 0.0001 if e.local else 0
            need = {k for k, v in agg.items() if SLOT_RE.match(k) and not k.startswith("bagimsiz") and v and v > floor}
            if need <= names.keys():
                break
        return names, used

    # ------------------------------------------------------------------ satırlar
    def _turkiye_rows(self, e: Election) -> tuple[dict, dict, list[str]]:
        ep = ysk.sonuc_ep(e.secim_id, e.secim_turu, yurt_ici_disi=3)
        rows = self.client.get(ep)
        domestic = next((r for r in rows if "İÇİ" in (r.get("il_ADI") or "")), None)
        abroad = next((r for r in rows if "DIŞI" in (r.get("il_ADI") or "")), None)
        if not domestic or (not abroad and not e.local):  # yerelde yurt dışı sandığı yoktur
            raise ysk.YskError("YSK Türkiye toplam satırları beklenen biçimde değil")
        return domestic, abroad, [ep]

    def _turkiye_agg(self, e: Election) -> tuple[dict, dict, list[str]]:
        """Türkiye toplamı: oylar yurt içi + yurt dışı, kayıtlı seçmen/oy kullanan yalnız yurt içi (API sınırı).

        Dönüş: (agg, extra, endpoints). ``extra`` get_results'a eklenen ayrıntıdır."""
        dom, abr, eps = self._turkiye_rows(e)
        if abr is None:  # yerel seçim: yalnız yurt içi sandıklar
            agg = sum_rows([dom])
            agg["secmen_SAYISI"] = _num(dom, "secmen_SAYISI")
            agg["oy_KULLANAN_SECMEN_SAYISI"] = _num(dom, "oy_KULLANAN_SECMEN_SAYISI")
            return agg, {}, eps
        agg = sum_rows([dom, abr])
        agg["secmen_SAYISI"] = _num(dom, "secmen_SAYISI")
        agg["oy_KULLANAN_SECMEN_SAYISI"] = _num(dom, "oy_KULLANAN_SECMEN_SAYISI")
        extra = {
            "voters_who_voted_incl_abroad": _num(dom, "oy_KULLANAN_SECMEN_SAYISI") + _num(abr, "oy_KULLANAN_SECMEN_SAYISI"),
            "breakdown": {
                "yurt_ici": {"voters_who_voted": _num(dom, "oy_KULLANAN_SECMEN_SAYISI"),
                             "valid_votes": _num(dom, "gecerli_OY_TOPLAMI")},
                "yurt_disi": {"voters_who_voted": _num(abr, "oy_KULLANAN_SECMEN_SAYISI"),
                              "valid_votes": _num(abr, "gecerli_OY_TOPLAMI")},
            },
        }
        return agg, extra, eps

    def election_names(self, e: Election) -> tuple[dict[str, str], list[str]]:
        """Seçimin slot (column_NAME) -> parti/aday adı eşlemesi (Türkiye toplamına göre), bellekte tutulur."""
        if e.id not in self._names_memo:
            agg, _extra, eps = self._turkiye_agg(e)
            names, used = self.slot_names(e, agg)
            self._names_memo[e.id] = (names, eps + used)
        return self._names_memo[e.id]

    # ------------------------------------------------------------------ birimler (karşılaştırma/sıralama)
    def turkiye_unit(self, e: Election) -> dict:
        agg, _extra, eps = self._turkiye_agg(e)
        return {"key": "turkiye", "name": e.turkiye_name, "province": None,
                "province_id": None, "district_id": None, "name_raw": "Türkiye", "agg": agg, "endpoints": eps}

    def il_units(self, e: Election) -> list[dict]:
        rows, eps = self._all_il_rows(e)
        grouped: dict[int, list[dict]] = {}
        for r in rows:
            grouped.setdefault(r["il_ID"], []).append(r)
        out = []
        for il, rs in sorted(grouped.items()):
            nm = _base_il_name(rs[0]["il_ADI"])
            out.append({"key": il, "name": title_tr(nm), "name_raw": nm, "province": title_tr(nm),
                        "province_id": il, "district_id": None, "agg": sum_rows(rs), "endpoints": eps})
        return out

    def ilce_units(self, e: Election, prov: dict | None = None) -> list[dict]:
        """İlçe birimleri. ``prov`` verilirse yalnız o il (tek istek); yoksa Türkiye geneli (toplu veri şart)."""
        def build(p: dict, rows: list[dict], eps: list[str]) -> list[dict]:
            return [{"key": (p["il_id"], fold(r["ilce_ADI"])), "name": title_tr(r["ilce_ADI"]),
                     "name_raw": r["ilce_ADI"], "province": title_tr(p["name"]), "province_id": p["il_id"],
                     "district_id": _did(r), "agg": r, "endpoints": eps} for r in rows]

        if prov is not None:
            rows, eps = self._ilce_rows(e, prov)
            return build(prov, rows, eps)
        self.ensure_ilce(e)
        if e.id not in self._ilce_memo:
            units: list[dict] = []
            for p in self.provinces(e):
                rows, eps = self._ilce_rows(e, p)
                units.extend(build(p, rows, eps))
            self._ilce_memo[e.id] = units
        return self._ilce_memo[e.id]

    def _all_il_rows(self, e: Election) -> tuple[list[dict], list[str]]:
        """Tek istekle bütün il (çevre) satırları; 'İLLER TOPLAMI' satırı atılır."""
        ep = ysk.sonuc_ep(e.secim_id, e.secim_turu, yurt_ici_disi=1)
        rows = [r for r in self.client.get(ep) if r.get("il_ID")]
        return rows, [ep]

    def _ilce_ep(self, e: Election, prov: dict) -> str:
        # ilId verilir, secimCevresiId verilmez: çok çevreli ilde (İstanbul, Ankara...) tüm ilçeler tek istekte gelir.
        return ysk.sonuc_ep(e.secim_id, e.secim_turu, il_id=prov["il_id"])

    def _ilce_rows(self, e: Election, prov: dict) -> tuple[list[dict], list[str]]:
        """Bir ilin ilçe toplam satırları (il başına tek istek)."""
        ep = self._ilce_ep(e, prov)
        return [r for r in self.client.get(ep) if r.get("ilce_ID")], [ep]

    # ------------------------------------------------------------------ hazırlık (toplu ilçe verisi)
    def ilce_progress(self, e: Election, fetch: bool = True) -> tuple[int, int]:
        """(hazır il sayısı, toplam il). ``fetch=False``: il listesi önbellekte yoksa ağa çıkmadan (0, 0)."""
        if not fetch and not self.client.cached(ysk.il_list_ep(e.secim_id, e.secim_turu, 1)):
            return 0, 0
        provs = self.provinces(e)
        done = sum(1 for p in provs if self.client.cached(self._ilce_ep(e, p)))
        return done, len(provs)

    def ilce_ready(self, e: Election, fetch: bool = True) -> bool:
        done, total = self.ilce_progress(e, fetch)
        return total > 0 and done == total

    def not_ready_message(self, e: Election) -> str:
        done, total = self.ilce_progress(e)
        left = total - done
        secs = int(left * SECONDS_PER_REQUEST)
        return (f"'{e.id}' için ilçe verisi bu bilgisayara henüz indirilmedi ({done}/{total} il hazır). "
                f"Tek seferlik indirme: {left} küçük istek, YSK'ya nazik davranıldığı için yaklaşık "
                f"{secs} sn ({secs // 60 + (1 if secs % 60 else 0)} dk). Şunlardan birini yapın: "
                f"(1) prepare_data aracını election='{e.id}' ile çağırın (her çağrı en çok 45 sn indirir; "
                f"'complete' true olana dek yineleyin), ya da (2) terminalde `turkiye-secim-mcp --hazirla {e.id}` "
                f"çalıştırın. Hazırlıktan sonra bu sorgular birkaç saniyede biter.")

    def ensure_ilce(self, e: Election) -> None:
        if not self.ilce_ready(e):
            raise DataNotReadyError(self.not_ready_message(e))

    def prepare(self, e: Election, progress=None, max_seconds: float | None = None) -> dict:
        """Seçimin temel verisini (Türkiye, il, parti adları) ve 81 ilin ilçe verisini bir kerede indirir.

        ``progress(done, total, label)`` her ilçe isteğinden sonra çağrılır. ``max_seconds`` dolarsa durur; ilerleme
        önbellekte kalır, yeniden çağırınca kalandan devam edilir."""
        t0 = time.monotonic()
        req0 = self.client.network_requests
        if progress:
            progress(0, 1, f"{e.id}: temel veriler (Türkiye, il, parti adları)")
        self.election_names(e)
        self._all_il_rows(e)
        provs = self.provinces(e)
        total = len(provs)
        done = 0
        complete = True
        for p in provs:
            ep = self._ilce_ep(e, p)
            if not self.client.cached(ep):
                if max_seconds is not None and time.monotonic() - t0 > max_seconds:
                    complete = False
                    continue
                self.client.get(ep)
            done += 1
            if progress:
                progress(done, total, f"{e.id}: {title_tr(p['name'])}")
        self._ilce_memo.pop(e.id, None)
        left = total - done
        return {
            "election": e.public(), "ilce_done": done, "ilce_total": total, "complete": complete,
            "requests_made": self.client.network_requests - req0,
            "elapsed_seconds": round(time.monotonic() - t0, 1),
            "remaining_seconds_estimate": int(left * SECONDS_PER_REQUEST),
            "message": ("Hazır: bu seçim için il ve ilçe sorguları artık ağsız ve hızlıdır." if complete else
                        f"{done}/{total} il indirildi; kalan {left} il için prepare_data'yı yeniden çağırın."),
        }

    def data_status(self) -> list[dict]:
        out = []
        for e in ELECTIONS:
            done, total = self.ilce_progress(e, fetch=False)
            out.append({"id": e.id, "ilce_done": done, "ilce_total": total,
                        "ready": total > 0 and done == total})
        return out

    # ------------------------------------------------------------------ yer dizini
    def _place_source(self) -> Election | None:
        """İlçe adı dizini için hazır bir seçim: önce 2023 MV, sonra yeniden eskiye."""
        order = [get_election(PLACE_ELECTION)] + [x for x in reversed(ELECTIONS)
                                                  if x.id != PLACE_ELECTION and not x.local]
        for e in order:
            if self.ilce_ready(e, fetch=False):
                return e
        return None

    def place_index(self, election: Election | None = None) -> list[dict]:
        """Hazır bir seçimin ilçe satırlarından yer dizini (ağ yok); hazır seçim yoksa DataNotReadyError.
        ``election`` verilirse o seçimin birimleri (yerelde belediye satırları) kullanılır."""
        if election is not None:
            self.ensure_ilce(election)
            e = election
        else:
            e = self._place_source()
        if e is None:
            raise DataNotReadyError(self.not_ready_message(get_election(PLACE_ELECTION)))
        return [{"il_id": u["province_id"], "province": u["province"], "ilce_id": u["district_id"],
                 "name": u["name_raw"]} for u in self.ilce_units(e)]

    def search_place(self, query: str, level: str | None = None, limit: int = 5,
                     election: str | None = None) -> dict:
        own = get_election(election) if election else None
        e = own or get_election(PLACE_ELECTION)
        key = fold(query)
        if not key:
            raise PlaceError("Boş sorgu")
        scored: list[tuple[float, dict]] = []

        def score(name: str) -> int | None:
            n = fold(name)
            if n == key:
                return 0
            if n.startswith(key):
                return 1
            if key in n:
                return 2
            return None

        notes: list[str] = []
        provs = self.provinces(e)
        if level in (None, "il"):
            for p in provs:
                s = score(p["name"])
                if s is not None:
                    scored.append((s, {"id": f"il:{p['il_id']}", "name": title_tr(p["name"]),
                                       "province": title_tr(p["name"]), "level": "il",
                                       "province_id": p["il_id"], "district_id": None}))
        il_hits = [s for s in scored if s[1]["level"] == "il"]
        index_ready = self.ilce_ready(own, fetch=False) if own else self._place_source() is not None
        want_ilce = level == "ilce" or (level is None and (not il_hits or index_ready))
        complete = True
        if want_ilce:
            try:
                entries = self.place_index(own)
            except DataNotReadyError:
                if level == "ilce" or not il_hits:
                    raise
                entries, complete = [], False
                notes.append("İlçe araması için ilçe verisi henüz indirilmedi; yalnız il eşleşmeleri gösterildi. "
                             + self.not_ready_message(e))
            for r in entries:
                s = score(r["name"])
                if s is not None:
                    scored.append((s + (0 if level == "ilce" else 0.5), {
                        "id": f"ilce:{r['il_id']}:{r['ilce_id']}", "name": title_tr(r["name"]),
                        "province": title_tr(r["province"]), "level": "ilce",
                        "province_id": r["il_id"], "district_id": r["ilce_id"]}))
        elif level is None and il_hits:
            notes.append("İl eşleşmesi bulundu; ilçe de aramak için level='ilce' verin.")
        scored.sort(key=lambda t: (t[0], t[1]["name"]))
        places = [p for _, p in scored[:max(1, limit)]]
        return {"places": places, "index_election": e.id, "index_complete": complete, "notes": notes,
                "sources": self._sources([ysk.il_list_ep(e.secim_id, e.secim_turu, 1)])}

    def resolve_district(self, e: Election, province: dict, text: str) -> tuple[dict, list[dict], list[str]]:
        rows, eps = self._ilce_rows(e, province)
        key = fold(text)
        if key.startswith("ilce:"):
            key = key.split(":")[-1]
        exact = [r for r in rows if fold(r["ilce_ADI"]) == key or str(_did(r)) == key]
        hits = exact or [r for r in rows if key and key in fold(r["ilce_ADI"])]
        if len(hits) > 1:  # yerel: "ADIYAMAN" hem merkez belediyesine hem "ADIYAMAN MERKEZ - X" beldelerine uyar
            centres = [r for r in hits if not r.get("belde_ID")]
            if len(centres) == 1:
                hits = centres
        if len(hits) == 1:
            return hits[0], rows, eps
        if not hits:
            raise PlaceError(f"{title_tr(province['name'])} ilinde '{text}' ilçesi yok. Ilçeler: "
                             + ", ".join(sorted(title_tr(r["ilce_ADI"]) for r in rows)))
        raise PlaceError(f"'{text}' birden çok ilçeye uyuyor: "
                         + ", ".join(title_tr(r["ilce_ADI"]) for r in hits))

    def find_province_of_district(self, e: Election, text: str) -> dict:
        """İl verilmeden ilçe adından ili bul (yalnız tek eşleşme kabul edilir)."""
        places = self.search_place(text, level="ilce", limit=10, election=e.id if e.local else None)["places"]
        found = [p for p in places if fold(p["name"]) == fold(text)] or places
        provs = {p["province_id"] for p in found}
        if len(provs) == 1:
            return self.resolve_province(e, str(provs.pop()))
        if not provs:
            raise PlaceError(f"İlçe bulunamadı: '{text}'")
        raise PlaceError(f"'{text}' birden çok ilde var ({', '.join(sorted({p['province'] for p in found}))}); "
                         "province de verin.")

    # ------------------------------------------------------------------ sonuç
    def _build_result(self, e: Election, agg: dict, scope: dict, endpoints: list[str],
                      extra: dict | None = None, prefer: list[tuple[int, int]] | None = None) -> dict:
        names, baslik_eps = self.slot_names(e, agg, prefer)
        endpoints = endpoints + baslik_eps
        valid = _num(agg, "gecerli_OY_TOPLAMI")
        registered = _num(agg, "secmen_SAYISI") or None
        voted = _num(agg, "oy_KULLANAN_SECMEN_SAYISI")
        res: dict[str, Any] = {
            "election": e.public(),
            "scope": scope,
            "data_label": DATA_LABEL,
            "data_label_text": DATA_LABEL_TEXT,
            "registered_voters": registered,
            "voters_who_voted": voted,
            "turnout_pct": _pct(voted, registered) if registered else None,
            "valid_votes": valid,
            "invalid_votes": _num(agg, "gecersiz_OY_TOPLAMI"),
        }
        entries = []
        if e.candidate_style:
            for col, name in names.items():
                m = SLOT_RE.match(col)
                if m and m.group(1) == "bagimsiz":
                    entries.append({"name": name, "votes": _num(agg, col),
                                    "pct_of_valid": _pct(_num(agg, col), valid)})
            entries.sort(key=lambda x: -x["votes"])
            res["choices" if e.kind == KIND_HOY else "candidates"] = entries
        else:
            alliances = []
            for col in sorted(agg):
                m = SLOT_RE.match(col)
                if not m or m.group(1) == "bagimsiz" or not _num(agg, col):
                    continue
                name = names.get(col, f"{col} (ad çözümlenemedi)")
                item = {"name": name, "votes": _num(agg, col),
                        "pct_of_valid": _pct(_num(agg, col), valid)}
                (alliances if m.group(1) == "ittifak" else entries).append(item)
            entries.sort(key=lambda x: -x["votes"])
            alliances.sort(key=lambda x: -x["votes"])
            res["parties"] = entries
            if e.kind == KIND_MV:
                res["alliance_marked_votes_raw"] = alliances
            res["independents_total_votes"] = _num(agg, "bagimsiz_TOPLAM_OY")
        if extra:
            res.update(extra)
        res["sources"] = self._sources(endpoints)
        res["snapshot_date"] = (self._snapshot(endpoints) or date.today().isoformat())
        res["caveats"] = self._caveats(e, scope)
        res["summary"] = self._summary(res)
        return res

    def get_results(self, election: str, province: str | None = None, district: str | None = None,
                    office: str | None = None, vote_basis: str = "raw") -> dict:
        e = get_election(election)
        if vote_basis != "raw":
            raise UnsupportedError("vote_basis='alliance_distributed' bu sürümde yok: ittifak oylarının "
                                   "dağıtımı YSK kaynağıyla doğrulanana kadar yalnız ham değerler verilir.")
        if office and office != e.kind:
            raise UnsupportedError(f"'{e.id}' seçimi '{e.kind}' türündedir; office='{office}' bu seçimde yok.")
        if district and not province:
            prov = self.find_province_of_district(e, district)
        elif province:
            prov = self.resolve_province(e, province)
        else:
            prov = None
        if prov is None:
            agg, extra, eps = self._turkiye_agg(e)
            return self._build_result(e, agg, {"level": "turkiye", "name": e.turkiye_name}, eps, extra)
        pname = title_tr(prov["name"])
        prefer = [(prov["il_id"], c) for c in prov["cevre_ids"]]
        if district:
            row, _rows, eps = self.resolve_district(e, prov, district)
            scope = {"level": "ilce", "name": title_tr(row["ilce_ADI"]), "province": pname,
                     "province_id": prov["il_id"], "district_id": _did(row)}
            return self._build_result(e, row, scope, eps, prefer=prefer)
        rows, eps = self._all_il_rows(e)
        mine = [r for r in rows if r["il_ID"] == prov["il_id"]]
        scope = {"level": "il", "name": pname, "province": pname, "province_id": prov["il_id"]}
        return self._build_result(e, sum_rows(mine), scope, eps, prefer=prefer)

    # ------------------------------------------------------------------ katılım
    def get_turnout(self, election: str, level: str = "il", province: str | None = None,
                    order: str = "asc", top_n: int = 10) -> dict:
        e = get_election(election)
        if level not in ("il", "ilce"):
            raise UnsupportedError("level 'il' ya da 'ilce' olmalı")
        reverse = order == "desc"

        def trow(name: str, prov_name: str, agg: dict, ids: dict) -> dict:
            reg = _num(agg, "secmen_SAYISI")
            vot = _num(agg, "oy_KULLANAN_SECMEN_SAYISI")
            return {"name": name, "province": prov_name, **ids, "registered_voters": reg,
                    "voters_who_voted": vot, "turnout_pct": _pct(vot, reg),
                    "valid_votes": _num(agg, "gecerli_OY_TOPLAMI"),
                    "invalid_votes": _num(agg, "gecersiz_OY_TOPLAMI")}

        if level == "il":
            rows, eps = self._all_il_rows(e)
            grouped: dict[int, list[dict]] = {}
            for r in rows:
                grouped.setdefault(r["il_ID"], []).append(r)
            table = [trow(title_tr(_base_il_name(rs[0]["il_ADI"])), title_tr(_base_il_name(rs[0]["il_ADI"])),
                          sum_rows(rs), {"province_id": il}) for il, rs in grouped.items()]
            total = trow(e.turkiye_name if e.local else "Türkiye (yurt içi)", "", sum_rows(rows), {})
            scope = {"level": "turkiye_il_siralamasi"}
            if province:
                prov = self.resolve_province(e, province)
                table = [t for t in table if t["province_id"] == prov["il_id"]]
                scope = {"level": "il", "province": title_tr(prov["name"])}
        else:
            if not province:
                units = self.ilce_units(e)  # toplu ilçe verisi şart; yoksa DataNotReadyError
                eps = sorted({ep for u in units for ep in u["endpoints"]})
                table = [trow(u["name"], u["province"], u["agg"],
                              {"province_id": u["province_id"], "district_id": u["district_id"]}) for u in units]
                total = trow(e.turkiye_name if e.local else "Türkiye (yurt içi, ilçe toplamı)", "",
                             sum_rows([u["agg"] for u in units]), {})
                scope = {"level": "turkiye_ilce_siralamasi"}
            else:
                prov = self.resolve_province(e, province)
                rows, eps = self._ilce_rows(e, prov)
                table = [trow(title_tr(r["ilce_ADI"]), title_tr(prov["name"]), r,
                              {"province_id": prov["il_id"], "district_id": r["ilce_ID"]}) for r in rows]
                total = trow(title_tr(prov["name"]) + " (toplam)", title_tr(prov["name"]), sum_rows(rows),
                             {"province_id": prov["il_id"]})
                scope = {"level": "ilce", "province": title_tr(prov["name"])}
        table.sort(key=lambda t: (t["turnout_pct"] is None, -(t["turnout_pct"] or 0) if reverse else (t["turnout_pct"] or 0)))
        shown = table[:max(1, top_n)]
        res = {
            "election": e.public(), "scope": scope, "order": order, "rows": shown,
            "rows_total": len(table), "scope_total": total,
            "data_label": DATA_LABEL, "data_label_text": DATA_LABEL_TEXT,
            "sources": self._sources(eps),
            "snapshot_date": self._snapshot(eps) or date.today().isoformat(),
            "caveats": self._caveats(e, scope, turnout=True),
        }
        res["summary"] = self._turnout_summary(res)
        return res

    # ------------------------------------------------------------------ ortak
    def _sources(self, endpoints: list[str]) -> list[dict]:
        out = []
        for ep in endpoints:
            out.append({"name": "YSK Açık Veri Portalı", "portal": PORTAL_URL,
                        "endpoint": ep.split("?")[0], "url": ysk.BASE_URL + ep,
                        "retrieved_at": self.client.retrieved_at(ep)})
        return out

    def _snapshot(self, endpoints: list[str]) -> str | None:
        stamps = [self.client.retrieved_at(ep) for ep in endpoints]
        stamps = [s for s in stamps if s]
        return min(stamps)[:10] if stamps else None

    def _caveats(self, e: Election, scope: dict, turnout: bool = False) -> list[str]:
        c = [DATA_LABEL_TEXT, LICENSE_NOTE]
        if e.kind == KIND_MV and e.date >= "2018":
            c.append("İttifak işaretli oylar (alliance_marked_votes_raw) ham halde ayrı tutulur ve partilere "
                     "dağıtılmaz; YSK'nın ilan ettiği parti toplamları bu oyların dağıtılmış halidir, bu yüzden "
                     "buradaki parti oyları ilan edilenden küçük olabilir (Hatay 2023: AK Parti ham 286.568, "
                     "ilan edilen 290.055).")
            c.append("Bağımsız adaylar tek kalemde (independents_total_votes); parti yüzdeleri geçerli oy "
                     "üzerinden hesaplanır.")
        if e.kind == KIND_MV and e.date < "2018":
            c.append("Bağımsız adaylar tek kalemde (independents_total_votes); parti yüzdeleri geçerli oy "
                     "üzerinden hesaplanır. Bu seçimde ittifak oyu yoktur.")
        if e.date.startswith("2018"):
            c.append("2018: cumhurbaşkanı seçiminde yurt içi toplamlar YSK'nın Resmî Gazete ilanıyla birebir tutar; "
                     "Türkiye toplamı ise yurt dışı/gümrük kaleminde ilandan çok az küçüktür (Erdoğan: ilan "
                     "26.330.823, API 26.330.141). Milletvekili seçiminde geçerli oy API'de 50.136.265, ilanda "
                     "50.137.175 (910 oy fark). Fark nedeni doğrulanamadı.")
        if e.kind == KIND_HOY:
            c.append("Halkoylamasında seçenekler EVET ve HAYIR'dır ('choices'); yüzdeler geçerli oy üzerindendir.")
        if e.local:
            c.append("Yerel seçim sonuçları parti sütunlarıdır; ittifak sütunu yoktur. Ortak aday varsa oyu adayı "
                     "çıkaran partinin sütununda görünür; kimin kimi desteklediği bu araçta yoktur. Bağımsız "
                     "adaylar tek kalemde (independents_total_votes). Kayıtlı seçmen sayısı API'de resmî ilandan "
                     "biraz farklı olabilir (2024 büyükşehir: API 47.899.347, ilan 47.867.134).")
            if scope.get("level") in ("turkiye", "turkiye_il_siralamasi", "turkiye_ilce_siralamasi"):
                c.append(f"Bu seçimde 'turkiye' düzeyi: {e.turkiye_name}. Yurt dışı sandığı yoktur.")
        elif scope.get("level") in ("turkiye", "turkiye_il_siralamasi", "turkiye_ilce_siralamasi"):
            c.append("Türkiye düzeyinde kayıtlı seçmen ve katılım yalnız yurt içi sandıklar içindir "
                     "(API yurt dışı seçmen sayısını bu satırda vermiyor); oylar yurt içi + yurt dışı toplamıdır.")
        c.extend(ELECTION_CAVEATS.get(e.id, []))
        if e.kind == KIND_MV and scope.get("level") in ("il", "ilce") and scope.get("province") in (
                "İstanbul", "Ankara", "İzmir", "Bursa"):
            c.append("Bu il birden çok seçim çevresine bölünür; il sonuçları çevre satırlarının toplamıdır.")
        return c

    def _summary(self, r: dict) -> str:
        sc = r["scope"]
        top = (r.get("candidates") or r.get("choices") or r.get("parties") or [])[:3]
        lead = "; ".join(f"{t['name']} {_n(t['votes'])} oy (%{t['pct_of_valid']})" for t in top)
        turn = f"katılım %{r['turnout_pct']}" if r["turnout_pct"] is not None else "katılım hesaplanamadı"
        return (f"{r['election']['name']} - {sc['name']} (HAM YSK API verisi): geçerli oy "
                f"{_n(r['valid_votes'])}, {turn}. İlk üç: {lead}.")

    def _turnout_summary(self, r: dict) -> str:
        t = r["scope_total"]
        return (f"{r['election']['name']} - {t['name']} (HAM YSK API verisi): kayıtlı seçmen "
                f"{_n(t['registered_voters'])}, oy kullanan {_n(t['voters_who_voted'])}, "
                f"katılım %{t['turnout_pct']}.")
