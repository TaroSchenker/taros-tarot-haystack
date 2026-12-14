"""Native Haystack 2.x/3.x components for the 78-card Rider-Waite-Smith tarot deck
and the keyless Taro's Tarot public REST API (https://tarostarot.com/developers).
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from importlib import resources
from typing import Any, Dict, List, Optional

from haystack import Document, component

API_BASE = "https://tarostarot.com/api/v1"
USER_AGENT = "taros-tarot-haystack/0.1.0 (+https://tarostarot.com/developers)"

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NUM_WORDS = {
    "0": "fool",
    "1": "ace",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
    "10": "ten",
}
_ELEMENTS = {
    None: "archetype",
    "wands": "fire",
    "cups": "water",
    "swords": "air",
    "pentacles": "earth",
}


def _load_bundled_deck() -> List[Dict[str, Any]]:
    raw = resources.files("taros_tarot_haystack.data").joinpath("cards.json").read_text(encoding="utf-8")
    return json.loads(raw)


_DECK: List[Dict[str, Any]] = _load_bundled_deck()
_CARDS_BY_SLUG: Dict[str, Dict[str, Any]] = {c["slug"]: c for c in _DECK}


def normalize_card_slug(query: str) -> Optional[str]:
    """Normalize a card name, shorthand ('3 of cups'), or slug against the strict 78-card allowlist."""
    if not isinstance(query, str) or not query.strip():
        return None
    cleaned = re.sub(r"['\u2019]", "", query.strip().lower())
    tokens = [t for t in re.split(r"[^a-z0-9]+", cleaned) if t]
    if not tokens:
        return None
    slug = "-".join(_NUM_WORDS.get(t, t) for t in tokens)
    if slug in _CARDS_BY_SLUG:
        return slug
    if f"the-{slug}" in _CARDS_BY_SLUG:
        return f"the-{slug}"
    return None


def _http_get_json(url: str, timeout: float) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _card_to_document(card: Dict[str, Any], orientation: Optional[str] = None, date: Optional[str] = None) -> Document:
    slug = card["slug"]
    name = card["name"]
    arcana = card.get("arcana", "major")
    suit = card.get("suit")
    up_kw = card.get("uprightKeywords") or card.get("keywords", {}).get("upright", [])
    rev_kw = card.get("reversedKeywords") or card.get("keywords", {}).get("reversed", [])
    upright = card.get("upright", "")
    reversed_text = card.get("reversed", "")
    guide_url = card.get("url") or f"https://tarostarot.com/tarot-cards/{slug}"

    lines = [
        f"{name} ({arcana.title()} Arcana" + (f", {suit.title()}" if suit else "") + ")",
        f"Upright keywords: {', '.join(up_kw)}",
        f"Upright meaning: {upright}",
        f"Reversed keywords: {', '.join(rev_kw)}",
        f"Reversed meaning: {reversed_text}",
    ]
    if orientation:
        lines.insert(1, f"Orientation: {orientation}" + (f" ({date})" if date else ""))

    meta: Dict[str, Any] = {
        "slug": slug,
        "name": name,
        "arcana": arcana,
        "suit": suit or "major",
        "element": _ELEMENTS.get(suit, "archetype"),
        "source_url": guide_url,
    }
    if "number" in card:
        meta["number"] = card["number"]
    if orientation:
        meta["orientation"] = orientation
    if date:
        meta["date"] = date
    if card.get("image"):
        meta["image_url"] = card["image"]

    doc_id = f"tarot:{slug}" + (f":{date}" if date else "")
    return Document(id=doc_id, content="\n".join(lines), meta=meta)


@component
class TarosTarotDeckLoader:
    """Loads the 78-card Rider-Waite-Smith tarot reference deck as Haystack Documents.

    Runs 100% locally with no network calls or API keys required.
    """

    def __init__(self, arcana: Optional[str] = None, suit: Optional[str] = None) -> None:
        if arcana is not None and arcana not in ("major", "minor"):
            raise ValueError("arcana must be 'major', 'minor', or None")
        if suit is not None and suit not in ("wands", "cups", "swords", "pentacles"):
            raise ValueError("suit must be 'wands', 'cups', 'swords', 'pentacles', or None")
        self.arcana = arcana
        self.suit = suit

    @component.output_types(documents=List[Document])
    def run(
        self,
        arcana: Optional[str] = None,
        suit: Optional[str] = None,
    ) -> Dict[str, List[Document]]:
        active_arcana = arcana if arcana is not None else self.arcana
        active_suit = suit if suit is not None else self.suit
        docs: List[Document] = []
        for card in _DECK:
            if active_arcana and card["arcana"] != active_arcana:
                continue
            if active_suit and card["suit"] != active_suit:
                continue
            docs.append(_card_to_document(card))
        return {"documents": docs}


@component
class TarosTarotDailyCard:
    """Fetches the deterministic daily tarot card (or random draw) from the public
    Taro's Tarot REST API (https://tarostarot.com/api/v1/daily-card). No API key required.
    """

    def __init__(self, allow_reversed: bool = True, timeout: float = 10.0) -> None:
        self.allow_reversed = allow_reversed
        self.timeout = timeout

    @component.output_types(document=Document, card=Dict[str, Any])
    def run(
        self,
        date: Optional[str] = None,
        mode: str = "daily",
        allow_reversed: Optional[bool] = None,
    ) -> Dict[str, Any]:
        params: Dict[str, str] = {}
        if date is not None:
            if not _DATE_RE.match(date):
                raise ValueError("date must be formatted as YYYY-MM-DD")
            params["date"] = date
        elif mode == "random":
            params["mode"] = "random"
        elif mode != "daily":
            raise ValueError("mode must be 'daily' or 'random'")

        rev = self.allow_reversed if allow_reversed is None else allow_reversed
        if not rev:
            params["allowReversed"] = "false"

        qs = urllib.parse.urlencode(params)
        url = f"{API_BASE}/daily-card" + (f"?{qs}" if qs else "")
        data = _http_get_json(url, timeout=self.timeout)
        doc = _card_to_document(data, orientation=data.get("orientation"), date=data.get("date"))
        return {"document": doc, "card": data}


@component
class TarosTarotCardLookup:
    """Looks up a Rider-Waite-Smith tarot card by name, shorthand, or slug using the
    public Taro's Tarot API (with strict 78-card allowlist validation) or local fallback.
    """

    def __init__(self, offline: bool = False, timeout: float = 10.0) -> None:
        self.offline = offline
        self.timeout = timeout

    @component.output_types(document=Document, card=Dict[str, Any])
    def run(self, query: str) -> Dict[str, Any]:
        slug = normalize_card_slug(query)
        if not slug:
            raise ValueError(f"Unknown tarot card: {query!r}")
        if self.offline:
            card = dict(_CARDS_BY_SLUG[slug])
            card["url"] = f"https://tarostarot.com/tarot-cards/{slug}"
        else:
            url = f"{API_BASE}/cards/{urllib.parse.quote(slug, safe='')}"
            card = _http_get_json(url, timeout=self.timeout)
        return {"document": _card_to_document(card), "card": card}
