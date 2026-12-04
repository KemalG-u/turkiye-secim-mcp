"""Seçimler arası karşılaştırma, ilçe sıralaması ve kaynak bildirimi. MCP/FastMCP'den bağımsızdır.

Tüm sayılar YSK Açık Veri API'sinin HAM satırlarından hesaplanır (karar.md §3.5-1). Yüzde = parti oyu / geçerli oy.
Fark "puan" cinsindendir (yüzde puanı); oy farkı mutlak sayıdır. Yorum üretilmez.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from . import ysk
from .catalog import ELECTION_CAVEATS, ELECTIONS, KIND_MV, OFFICIAL_REFERENCES, Election, get_election
from .lineage import canonical_key, public_lineage, successors
from .service import (DATA_LABEL, DATA_LABEL_TEXT, LICENSE_NOTE, PORTAL_URL, PlaceError, SecimService,
                      UnsupportedError, _n, _num, _pct)
from .textutil import fold

INDEPENDENTS_KEY = "bagimsizlar"
MAX_LIST = 10  # eşleşmeyen birim adlarından en çok kaçı yanıta konur


def _delta_pp(pct_a: float | None, pct_b: float | None) -> float | None:
    return None if pct_a is None or pct_b is None else round(pct_b - pct_a, 2)


def _ratio(votes: int, valid: int) -> float | None:
    return 100.0 * votes / valid if valid else None


class Analysis:
    def __init__(self, svc: SecimService) -> None:
        self.svc = svc

    # ------------------------------------------------------------------ parti tabloları
    def parties_in(self, e: Election) -> dict[str, dict]:
        """Seçimde oyu olan parti/aday: kanonik anahtar -> {col, name}."""
        names, _eps = self.svc.election_names(e)
        agg = self.svc.turkiye_unit(e)["agg"]
        out: dict[str, dict] = {}
        for col, name in names.items():
            group = col.split("_")[0].rstrip("0123456789")
            if e.candidate_style:
                if group == "bagimsiz":
                    out[canonical_key(name)] = {"col": col, "name": name}
            elif group == "parti" and _num(agg, col) > 0:
                out[canonical_key(name)] = {"col": col, "name": name}
        if not e.candidate_style:
            out[INDEPENDENTS_KEY] = {"col": "bagimsiz_TOPLAM_OY", "name": "BAĞIMSIZLAR (toplam)"}
        return out

    @staticmethod
    def resolve_party(text: str, *tables: dict[str, dict]) -> str:
        key = canonical_key(text)
        if not key:
            raise UnsupportedError("Boş parti/aday adı")
        keys = {k for t in tables for k in t}
        if key in keys:
            return key
        hits = sorted(k for k in keys if key in k)
        if len(hits) == 1:
            return hits[0]
        names = sorted({v["name"] for t in tables for v in t.values()})
        if hits:
            shown = sorted({v["name"] for t in tables for k, v in t.items() if k in hits})
            raise UnsupportedError(f"'{text}' birden çok parti/adaya uyuyor: {', '.join(shown)}")
        raise UnsupportedError(f"'{text}' bu seçim(ler)de bulunamadı. Mevcut: {', '.join(names)}")

    # ------------------------------------------------------------------ ortak birim hesapları
    @staticmethod
    def _turnout(agg: dict) -> tuple[float | None, int, int]:
        reg = _num(agg, "secmen_SAYISI")
        vot = _num(agg, "oy_KULLANAN_SECMEN_SAYISI")
        return (_pct(vot, reg) if reg else None), reg, vot

    def _party_cells(self, agg_a: dict, agg_b: dict, pa: dict, pb: dict, key: str) -> dict:
        va_valid = _num(agg_a, "gecerli_OY_TOPLAMI")
        vb_valid = _num(agg_b, "gecerli_OY_TOPLAMI")
        ina, inb = pa.get(key), pb.get(key)
        votes_a = _num(agg_a, ina["col"]) if ina else None
        votes_b = _num(agg_b, inb["col"]) if inb else None
        ra = _ratio(votes_a, va_valid) if votes_a is not None else None
        rb = _ratio(votes_b, vb_valid) if votes_b is not None else None
        return {
            "name": (inb or ina)["name"], "name_a": ina["name"] if ina else None,
            "name_b": inb["name"] if inb else None,
            "votes_a": votes_a, "pct_a": round(ra, 2) if ra is not None else None,
            "votes_b": votes_b, "pct_b": round(rb, 2) if rb is not None else None,
            "delta_votes": (votes_b - votes_a) if votes_a is not None and votes_b is not None else None,
            "delta_pp": round(rb - ra, 2) if ra is not None and rb is not None else None,
        }

    def _unit_row(self, ua: dict, ub: dict, pa: dict, pb: dict, keys: list[str]) -> dict:
        ta, rega, vota = self._turnout(ua["agg"])
        tb, regb, votb = self._turnout(ub["agg"])
        return {
            "name": ub["name"], "province": ub["province"],
            "registered_voters_a": rega or None, "registered_voters_b": regb or None,
            "turnout_a": ta, "turnout_b": tb, "turnout_delta_pp": _delta_pp(ta, tb),
            "valid_votes_a": _num(ua["agg"], "gecerli_OY_TOPLAMI"), "valid_votes_b": _num(ub["agg"], "gecerli_OY_TOPLAMI"),
            "parties": sorted((self._party_cells(ua["agg"], ub["agg"], pa, pb, k) for k in keys),
                              key=lambda c: -max(c["pct_a"] or 0, c["pct_b"] or 0)),
        }

    @staticmethod
    def _match(units_a: list[dict], units_b: list[dict]) -> tuple[list[tuple[dict, dict]], list[dict], list[dict]]:
        by_b = {u["key"]: u for u in units_b}
        pairs, only_a = [], []
        for u in units_a:
            m = by_b.pop(u["key"], None)
            (pairs.append((u, m)) if m else only_a.append(u))
        return pairs, only_a, list(by_b.values())

    @staticmethod
    def _unmatched(only_a: list[dict], only_b: list[dict]) -> dict:
        def show(us: list[dict]) -> list[str]:
            return [f"{u['name']} ({u['province']})" if u["province"] else u["name"] for u in us[:MAX_LIST]]
        return {"only_in_a": len(only_a), "only_in_b": len(only_b),
                "only_in_a_names": show(only_a), "only_in_b_names": show(only_b)}

    def _lineage_notes(self, keys: list[str], pa: dict, pb: dict, eb: Election, ub: dict | None) -> list[dict]:
        out = []
        for k in keys:
            if k in pa and k not in pb:
                for item in successors(k, eb.id):
                    entry: dict[str, Any] = {k_: item[k_] for k_ in ("from_name", "to_name", "relation", "note", "sources")}
                    succ = pb.get(item["to_key"])
                    if succ and ub is not None:
                        valid = _num(ub["agg"], "gecerli_OY_TOPLAMI")
                        v = _num(ub["agg"], succ["col"])
                        entry["successor_votes_b"] = v
                        entry["successor_pct_b"] = round(_ratio(v, valid), 2) if valid else None
                        entry["merged_into_comparison"] = False
                    out.append(entry)
        return out

    def _base_caveats(self, ea: Election, eb: Election, scope_level: str) -> list[str]:
        c = [DATA_LABEL_TEXT, LICENSE_NOTE,
             "Yüzdeler parti oyunun geçerli oya oranıdır; 'delta_pp' yüzde PUANI farkıdır (B eksi A), "
             "'delta_votes' mutlak oy farkıdır. Yorum üretilmez."]
        if any(e.kind == KIND_MV and e.date >= "2018" for e in (ea, eb)):
            c.append("İttifak işaretli oylar (2018, 2023 milletvekili) partilere dağıtılmaz; parti oyları YSK'nın ilan "
                     "ettiği toplamdan küçük olabilir. Seçimler arası farkın bir kısmı bu dağıtım farkından gelebilir.")
        if ea.candidate_style != eb.candidate_style:
            c.append("İki seçim farklı türde (biri aday/seçenek, diğeri parti oyu esaslı; ör. milletvekili ve "
                     "cumhurbaşkanı ya da halkoylaması): parti ve aday adları eşleşmez; anlamlı olan yalnız katılım "
                     "farkıdır.")
        elif ea.kind != eb.kind:
            c.append("İki seçim farklı türde (ör. milletvekili ve yerel seçim): parti oyları adlarıyla eşleşir "
                     "ama farklı yarışların oylarıdır; farkı seçim türü farkından ayırmak mümkün değildir.")
        if any(e.local for e in (ea, eb)):
            c.append("Yerel seçim: 'ilce' düzeyi belediyedir (ilçe merkezi ve belde belediyeleri ayrı satır); "
                     "belde satırları 'İLÇE - BELDE' adıyla yalnız tek seçimde bulunabilir ve eşleşmeyenler "
                     "'unmatched' altında sayılır. Parti sütunları kişi değildir; ortak adaylar adayı çıkaran "
                     "partinin sütunundadır.")
        for e in (ea, eb):
            c.extend(ELECTION_CAVEATS.get(e.id, []))
        if scope_level in ("turkiye", "il_tablosu", "ilce_tablosu"):
            c.append("Türkiye düzeyinde kayıtlı seçmen ve katılım yalnız yurt içi sandıkları kapsar; oylar yurt içi + "
                     "yurt dışı toplamıdır.")
        if scope_level in ("ilce_tablosu", "ilce"):
            c.append("İlçeler seçimler arasında (il, ilçe adı) ile eşleştirilir (ilçe kimlikleri seçimler arası "
                     "sabit değildir); ilçe sınırı/adı değişenler eşleşmez ve 'unmatched' altında sayılır.")
        return c

    def _finish(self, res: dict, eps: list[str], ea: Election, eb: Election, scope_level: str) -> dict:
        eps = sorted(set(eps))
        res["data_label"] = DATA_LABEL
        res["sources"] = self.svc._sources(eps)
        res["snapshot_date"] = self.svc._snapshot(eps) or date.today().isoformat()
        res["caveats"] = self._base_caveats(ea, eb, scope_level) + res.pop("extra_caveats", [])
        return res

    # ------------------------------------------------------------------ compare_elections
    def compare_elections(self, election_a: str, election_b: str, province: str | None = None,
                          district: str | None = None, party: str | None = None, level: str | None = None,
                          top_n: int = 10, order: str = "desc") -> dict:
        ea, eb = get_election(election_a), get_election(election_b)
        if level not in (None, "il", "ilce"):
            raise UnsupportedError("level 'il' ya da 'ilce' olmalı")
        if order not in ("asc", "desc"):
            raise UnsupportedError("order 'asc' ya da 'desc' olmalı")
        if district and level:
            raise UnsupportedError("district verildiğinde level verilmez (tek ilçe karşılaştırılır)")
        svc = self.svc
        pa, pb = self.parties_in(ea), self.parties_in(eb)
        pkey = self.resolve_party(party, pa, pb) if party else None
        keys_all = list(pa) + [k for k in pb if k not in pa]
        keys = [pkey] if pkey else keys_all
        eps: list[str] = []
        for e in (ea, eb):
            eps += svc.election_names(e)[1]

        prov = None
        if district and not province:
            prov = svc.find_province_of_district(ea, district)
        elif province:
            prov = svc.resolve_province(ea, province)
            if all(p["il_id"] != prov["il_id"] for p in svc.provinces(eb)):
                raise PlaceError(f"{prov['name']} ili {eb.id} seçiminin il listesinde yok.")

        if not level and not district and not province:
            for e in (ea, eb):
                if e.partial:
                    raise UnsupportedError(f"'{e.id}' seçimi yalnız bazı illerde yapıldı ({e.turkiye_name}); Türkiye "
                                           "toplamı iki seçimde aynı kapsamda olmadığından karşılaştırılmaz. "
                                           "province='İstanbul' verin.")
        # --- tek birim (Türkiye, il, ilçe)
        if (not level and not district and not province) or (province and not district and level in (None, "il")):
            if prov is None:
                ua, ub = svc.turkiye_unit(ea), svc.turkiye_unit(eb)
                if ea.local or eb.local:
                    nm = ea.turkiye_name if ea.turkiye_name == eb.turkiye_name else                         f"{ea.turkiye_name} / {eb.turkiye_name}"
                    scope = {"level": "turkiye", "name": f"Toplam: {nm}"}
                else:
                    scope = {"level": "turkiye", "name": "Türkiye"}
                lvl = "turkiye"
            else:
                ua = next(u for u in svc.il_units(ea) if u["province_id"] == prov["il_id"])
                ub = next(u for u in svc.il_units(eb) if u["province_id"] == prov["il_id"])
                scope = {"level": "il", "name": ua["name"], "province_id": prov["il_id"]}
                lvl = "il"
            eps += ua["endpoints"] + ub["endpoints"]
            row = self._unit_row(ua, ub, pa, pb, keys)
            res = {"election_a": ea.public(), "election_b": eb.public(), "scope": scope, "unit": row,
                   "lineage": self._lineage_notes(keys, pa, pb, eb, ub)}
            res["summary"] = self._summary_unit(ea, eb, scope["name"], row)
            return self._finish(res, eps, ea, eb, lvl)

        if district:
            ra, _rows, _eps = svc.resolve_district(ea, prov, district)
            key = (prov["il_id"], fold(ra["ilce_ADI"]))
            ua = next(u for u in svc.ilce_units(ea, prov) if u["key"] == key)
            cand_b = svc.ilce_units(eb, prov)
            ub = next((u for u in cand_b if u["key"] == key), None)
            if ub is None:
                raise PlaceError(f"'{ua['name']}' ilçesi {eb.id} seçiminde aynı adla yok (ilçe adı ya da sınırı "
                                 f"değişmiş olabilir). {eb.id} ilçeleri: " + ", ".join(sorted(u["name"] for u in cand_b)))
            eps += ua["endpoints"] + ub["endpoints"]
            row = self._unit_row(ua, ub, pa, pb, keys)
            scope = {"level": "ilce", "name": ua["name"], "province": ua["province"],
                     "province_id": prov["il_id"], "district_id": ua["district_id"]}
            res = {"election_a": ea.public(), "election_b": eb.public(), "scope": scope, "unit": row,
                   "lineage": self._lineage_notes(keys, pa, pb, eb, ub)}
            res["summary"] = self._summary_unit(ea, eb, f"{ua['name']} / {ua['province']}", row)
            return self._finish(res, eps, ea, eb, "ilce")

        # --- tablo (il listesi ya da ilçe listesi)
        if level == "il":
            units_a, units_b = svc.il_units(ea), svc.il_units(eb)
            scope = {"level": "il_tablosu", "name": "Türkiye, il il"}
        elif province:  # level == "ilce"
            units_a, units_b = svc.ilce_units(ea, prov), svc.ilce_units(eb, prov)
            scope = {"level": "ilce_tablosu", "name": f"{units_a[0]['province'] if units_a else prov['name']} ilçeleri",
                     "province_id": prov["il_id"]}
        else:  # Türkiye geneli ilçe: toplu veri şart
            units_a, units_b = svc.ilce_units(ea), svc.ilce_units(eb)
            scope = {"level": "ilce_tablosu", "name": "Türkiye, ilçe ilçe"}
        pairs, only_a, only_b = self._match(units_a, units_b)
        rows = []
        for ua, ub in pairs:
            eps += ua["endpoints"] + ub["endpoints"]
            r = self._unit_row(ua, ub, pa, pb, keys if pkey else [])
            if pkey:
                c = r["parties"][0]
                r.update({k: c[k] for k in ("votes_a", "pct_a", "votes_b", "pct_b", "delta_votes", "delta_pp")})
                r.pop("parties")
            else:
                r.pop("parties")
            rows.append(r)
        sort_key = "delta_pp" if pkey else "turnout_delta_pp"
        rows.sort(key=lambda r: (r[sort_key] is None, -(r[sort_key] or 0) if order == "desc" else (r[sort_key] or 0)))
        shown = rows[:max(1, top_n)]
        res = {"election_a": ea.public(), "election_b": eb.public(), "scope": scope,
               "sorted_by": sort_key, "order": order, "rows": shown, "rows_total": len(rows),
               "unmatched": self._unmatched(only_a, only_b),
               "lineage": self._lineage_notes(keys, pa, pb, eb, None) if pkey else []}
        if pkey and pkey in pb and pkey not in pa:
            res["extra_caveats"] = [f"'{pb[pkey]['name']}' {ea.id} seçiminde yok; fark hesaplanamaz."]
        res["summary"] = self._summary_table(ea, eb, scope["name"], shown, sort_key, order, len(rows),
                                             pkey and (pb.get(pkey) or pa.get(pkey))["name"])
        return self._finish(res, eps, ea, eb, scope["level"])

    # ------------------------------------------------------------------ rank_districts
    def rank_districts(self, election: str, party: str | None = None, metric: str = "pct",
                       province: str | None = None, compare_to: str | None = None, order: str = "desc",
                       top_n: int = 10) -> dict:
        e = get_election(election)
        if metric not in ("pct", "votes", "turnout", "change_vs"):
            raise UnsupportedError("metric 'pct', 'votes', 'turnout' ya da 'change_vs' olmalı")
        if order not in ("asc", "desc"):
            raise UnsupportedError("order 'asc' ya da 'desc' olmalı")
        if metric == "change_vs" and not compare_to:
            raise UnsupportedError("metric='change_vs' için compare_to (karşılaştırılacak seçim) gerekli")
        if metric != "turnout" and not party:
            raise UnsupportedError("Bu metrik için party gerekli (katılım sıralaması için metric='turnout')")
        other = get_election(compare_to) if compare_to else None
        svc = self.svc
        pa = self.parties_in(e)
        pb = self.parties_in(other) if other else {}
        pkey = self.resolve_party(party, pa, *( [pb] if other else [] )) if party else None
        eps: list[str] = list(svc.election_names(e)[1])
        prov = svc.resolve_province(e, province) if province else None
        units = svc.ilce_units(e, prov)
        scope = ({"level": "ilce", "province": units[0]["province"] if units else prov["name"],
                  "province_id": prov["il_id"]} if prov else {"level": "turkiye_ilce_siralamasi"})
        unmatched = None
        other_units: dict = {}
        if other:
            eps += svc.election_names(other)[1]
            ou = svc.ilce_units(other, prov)
            pairs, only_a, only_b = self._match(units, ou)
            other_units = {a["key"]: b for a, b in pairs}
            unmatched = self._unmatched(only_a, only_b)
        rows = []
        for u in units:
            agg = u["agg"]
            valid = _num(agg, "gecerli_OY_TOPLAMI")
            turn, reg, vot = self._turnout(agg)
            row: dict[str, Any] = {"name": u["name"], "province": u["province"], "valid_votes": valid,
                                   "registered_voters": reg or None, "turnout_pct": turn}
            eps += u["endpoints"]
            if pkey and pkey in pa:
                v = _num(agg, pa[pkey]["col"])
                r = _ratio(v, valid)
                row.update({"votes": v, "pct": round(r, 2) if r is not None else None})
            if metric == "change_vs":
                ob = other_units.get(u["key"])
                if ob is None or pkey not in pb or pkey not in pa:
                    continue  # eşleşmeyen ilçe ya da iki seçimde de olmayan parti: sıralamaya girmez
                eps += ob["endpoints"]
                vb = _num(ob["agg"], pb[pkey]["col"])
                rb = _ratio(vb, _num(ob["agg"], "gecerli_OY_TOPLAMI"))
                # Değişim = seçim (yeni) eksi compare_to (referans), yüzde puanı
                row.update({"pct_other": round(rb, 2) if rb is not None else None, "votes_other": vb})
                row["delta_pp"] = (round(_ratio(row["votes"], valid) - rb, 2)
                                   if valid and rb is not None else None)
                row["delta_votes"] = row["votes"] - vb
                row["value"] = row["delta_pp"]
            elif metric == "pct":
                row["value"] = row.get("pct")
            elif metric == "votes":
                row["value"] = row.get("votes")
            else:
                row["value"] = turn
            rows.append(row)
        rows.sort(key=lambda r: (r["value"] is None, -(r["value"] or 0) if order == "desc" else (r["value"] or 0)))
        shown = rows[:max(1, top_n)]
        for i, r in enumerate(shown, 1):
            r["rank"] = i
        eps = sorted(set(eps))
        pname = (pa.get(pkey) or pb.get(pkey))["name"] if pkey else None
        res = {"election": e.public(), "compare_to": other.public() if other else None, "scope": scope,
               "metric": metric, "party": pname, "order": order, "rows": shown, "rows_total": len(rows),
               "data_label": DATA_LABEL, "sources": svc._sources(eps),
               "snapshot_date": svc._snapshot(eps) or date.today().isoformat()}
        if unmatched is not None:
            res["unmatched"] = unmatched
        caveats = [DATA_LABEL_TEXT, LICENSE_NOTE,
                   "Yüzde = parti oyu / geçerli oy; 'delta_pp' yüzde puanı farkıdır (seçim eksi compare_to)."]
        if e.kind == KIND_MV and e.date >= "2018":
            caveats.append("İttifak işaretli oylar partilere dağıtılmaz; parti oyu ilan edilenden küçük olabilir.")
        if e.local:
            caveats.append("Yerel seçim: sıralanan birimler belediyelerdir (ilçe merkezi ve belde belediyeleri); "
                           "parti sütunları kişi değil partidir.")
        caveats.extend(ELECTION_CAVEATS.get(e.id, []))
        if other is not None:
            caveats.append("İlçeler (il, ilçe adı) ile eşleştirilir; eşleşmeyenler sıralamaya girmez (bkz. 'unmatched').")
        if pkey and pkey not in pa:
            caveats.append(f"'{pname}' {e.id} seçiminde yok.")
        res["caveats"] = caveats
        res["summary"] = self._summary_rank(res)
        return res

    # ------------------------------------------------------------------ özetler
    @staticmethod
    def _fmt(x: float | None, plus: bool = False) -> str:
        if x is None:
            return "yok"
        return f"{x:+.2f}" if plus else f"{x:.2f}"

    def _summary_unit(self, ea: Election, eb: Election, where: str, row: dict) -> str:
        both = [c for c in row["parties"] if c["delta_pp"] is not None]
        shown = both[:3] if len(row["parties"]) > 1 else both
        parts = [f"{c['name']}: %{self._fmt(c['pct_a'])} -> %{self._fmt(c['pct_b'])} "
                 f"({self._fmt(c['delta_pp'], True)} puan)" for c in shown]
        only_one = len(row["parties"]) - len(both)
        turn = (f"katılım %{self._fmt(row['turnout_a'])} -> %{self._fmt(row['turnout_b'])} "
                f"({self._fmt(row['turnout_delta_pp'], True)} puan)")
        tail = f" {only_one} parti/aday yalnız bir seçimde yer aldığı için farkı yok." if only_one else ""
        if len(row["parties"]) == 1 and not both:
            c = row["parties"][0]
            tail = f" {c['name']} iki seçimin birinde yer almıyor; fark hesaplanamaz (bkz. 'lineage')."
        body = ("; ".join(parts) + ".") if parts else ""
        return f"{ea.id} -> {eb.id}, {where} (HAM YSK API verisi): {turn}. {body}{tail}".replace("..", ".")

    def _summary_table(self, ea: Election, eb: Election, where: str, rows: list[dict], key: str, order: str,
                       total: int, party_name: str | None) -> str:
        what = f"{party_name} oy oranı (puan)" if party_name else "katılım (puan)"
        valid = [r for r in rows if r[key] is not None]
        if not valid:
            return (f"{ea.id} -> {eb.id}, {where}, {total} birim: {what} farkı hesaplanamadı; ilgili parti iki "
                    f"seçimin birinde aynı adla yer almıyor (bkz. 'lineage', 'caveats').")
        head = ", ".join(f"{r['name']} {self._fmt(r[key], True)}" for r in valid[:3])
        return (f"{ea.id} -> {eb.id}, {where}, {total} birim, {what} değişimine göre "
                f"{'artıştan' if order == 'desc' else 'düşüşten'} sıralı (HAM YSK API verisi). İlk 3: {head}.")

    def _summary_rank(self, r: dict) -> str:
        what = {"pct": f"{r['party']} oy oranı", "votes": f"{r['party']} oy sayısı", "turnout": "katılım oranı",
                "change_vs": f"{r['party']} oy oranı değişimi (puan, {r['compare_to']['id'] if r['compare_to'] else ''} ile)"}[r["metric"]]
        top = ", ".join(f"{x['name']}" + (f" ({x['province']})" if x["province"] else "") + f" {self._fmt(x['value'], r['metric'] == 'change_vs') if r['metric'] != 'votes' else _n(x['value'] or 0)}"
                        for x in r["rows"][:3])
        return (f"{r['election']['id']}, {r['scope'].get('province') or 'Türkiye geneli'}, ilçe sıralaması: {what}, "
                f"{'yüksekten düşüğe' if r['order'] == 'desc' else 'düşükten yükseğe'}, {r['rows_total']} ilçe "
                f"(HAM YSK API verisi). İlk 3: {top}.")

    # ------------------------------------------------------------------ get_sources
    def get_sources(self) -> dict:
        svc = self.svc
        index = svc.client.cache_index()
        elections = []
        for e in ELECTIONS:
            token = f"secimId={e.secim_id}&"
            mine = [(ep, ts) for ep, ts in index if token in ep and f"secimTuru={e.secim_turu}" in ep]
            stamps = sorted(ts for _ep, ts in mine if ts)
            kinds = sorted({ep.split("?")[0] for ep, _ in mine})
            done, total = svc.ilce_progress(e, fetch=False)
            ilce = {"done": done, "total": total, "ready": total > 0 and done == total}
            elections.append({
                "id": e.id, "name": e.name, "ysk_secim_id": e.secim_id, "ysk_secim_turu": e.secim_turu,
                "endpoints_used": kinds, "cached_responses": len(mine),
                "first_downloaded": stamps[0] if stamps else None, "last_downloaded": stamps[-1] if stamps else None,
                "ilce_data": ilce, "official_reference": OFFICIAL_REFERENCES.get(e.id),
            })
        return {
            "data_owner": "Yüksek Seçim Kurulu (YSK)",
            "portal": PORTAL_URL, "api_base": ysk.BASE_URL,
            "data_label": DATA_LABEL, "data_label_text": DATA_LABEL_TEXT,
            "raw_vs_official": ("Bu paketin sayıları YSK Açık Veri API'sinin sandık toplamlarının HAM toplamıdır. "
                                "Resmî sonuç, YSK'nın kesin sonuç kararı ve Resmî Gazete'de yayımlanan ilandır; ittifak oyu "
                                "dağıtımı ve gümrük/yurt dışı kalemleri nedeniyle ikisi arasında fark olabilir. "
                                "Her seçim için resmî kaynak 'official_reference' alanında."),
            "license_note": LICENSE_NOTE,
            "license_detail": ("YSK için açık bir kullanım/yeniden dağıtım lisansı metni bulunamadı (karar.md §3.1); "
                               "yalnız YSK broşüründe 'veriler herkesin kullanımına uygun' ifadesi var. Bu paket veri "
                               "içermez ve veriyi depoda yayımlamaz; kod MIT lisanslıdır (VERI-LISANSI.md)."),
            "politeness": {"min_interval_seconds": ysk.MIN_INTERVAL, "timeout_seconds": ysk.TIMEOUT,
                           "user_agent": ysk.USER_AGENT, "cache_dir": str(svc.client.cache_dir),
                           "forbidden": "sonuc.ysk.gov.tr (CAPTCHA'lı tutanak görüntüleri) kullanılmaz"},
            "network_requests_this_session": svc.client.network_requests,
            "elections": elections,
            "party_lineage": public_lineage(),
            "party_lineage_note": ("Parti adları seçimler arasında çoğunlukla aynı kısaltmayla eşleşir; yalnız kaynağı "
                                   "gösterilebilen istisnalar 'party_lineage' içindedir. Emin olunmayan birleşme/devir "
                                   "eklenmemiştir."),
            "snapshot_date": date.today().isoformat(),
        }
