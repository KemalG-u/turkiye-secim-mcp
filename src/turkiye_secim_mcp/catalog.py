"""Dilim 1 seçim kataloğu: 2023 milletvekili ve cumhurbaşkanı (1. ve 2. tur).

``secim_id`` ve ``secim_turu`` YSK Açık Veri API'sinin ``getSecimDetayList`` yanıtından
(2026-12-04) alınmıştır; bunlar kimlik numarasıdır, seçim sonucu değildir.
"""

from __future__ import annotations

from dataclasses import dataclass

LEVELS = ("turkiye", "il", "ilce")


@dataclass(frozen=True)
class Election:
    id: str
    date: str
    name: str
    kind: str  # "milletvekili" | "cumhurbaskani"
    round: int | None
    secim_id: int
    secim_turu: int  # YSK: 8 = milletvekili, 9 = cumhurbaşkanı

    def public(self) -> dict:
        return {
            "id": self.id,
            "date": self.date,
            "name": self.name,
            "kind": self.kind,
            "round": self.round,
            "levels": list(LEVELS),
            "has_ballot_box_live": False,  # sandık düzeyi v0.2
        }


ELECTIONS: tuple[Election, ...] = (
    Election("2023-05-14-mv", "2023-05-14",
             "14 Mayıs 2023 Milletvekili Genel Seçimi (28. dönem)",
             "milletvekili", None, 20230, 8),
    Election("2023-05-14-cb", "2023-05-14",
             "14 Mayıs 2023 Cumhurbaşkanı Seçimi, 1. tur",
             "cumhurbaskani", 1, 20230, 9),
    Election("2023-05-28-cb", "2023-05-28",
             "28 Mayıs 2023 Cumhurbaşkanı Seçimi, 2. tur",
             "cumhurbaskani", 2, 20240, 9),
)

_BY_ID = {e.id: e for e in ELECTIONS}


def get_election(election_id: str) -> Election:
    key = (election_id or "").strip().lower()
    if key in _BY_ID:
        return _BY_ID[key]
    raise KeyError(f"Bilinmeyen seçim '{election_id}'. Geçerli kimlikler: {', '.join(_BY_ID)}")
