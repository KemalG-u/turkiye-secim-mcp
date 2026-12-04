"""Türkçe metin yardımcıları: arama için katlama ve görüntü için başlık biçimi."""

from __future__ import annotations

import re
import unicodedata

_FOLD = str.maketrans({
    "İ": "i", "I": "i", "ı": "i", "i": "i",
    "Ş": "s", "ş": "s", "Ğ": "g", "ğ": "g",
    "Ü": "u", "ü": "u", "Ö": "o", "ö": "o",
    "Ç": "c", "ç": "c",
})


def fold(text: str) -> str:
    """Büyük/küçük harf, Türkçe karakter ve aksan duyarsız karşılaştırma anahtarı."""
    text = (text or "").translate(_FOLD).lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text).strip()


def _tr_lower(word: str) -> str:
    return word.replace("İ", "i").replace("I", "ı").lower()


def _tr_upper_first(ch: str) -> str:
    return {"i": "İ", "ı": "I"}.get(ch, ch.upper())


def title_tr(text: str) -> str:
    """'İSKENDERUN' -> 'İskenderun', 'AFYONKARAHİSAR' -> 'Afyonkarahisar'."""
    def one(match: re.Match) -> str:
        w = _tr_lower(match.group(0))
        return _tr_upper_first(w[0]) + w[1:] if w else w
    return re.sub(r"[^\W\d_]+", one, text or "")
