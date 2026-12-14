"""Offline, bilingual FAQ matching. The returned answer is a passage from the handbook."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
WORD = re.compile("[a-zа-я0-9]+")
REFERENCE = re.compile(r"[0-9]{5,}|@|(?:\+?[0-9][ ().-]*){7,}")
LANGUAGES = ("ru", "en")


def normalized(text: str) -> str:
    return unicodedata.normalize("NFKC", text).lower().replace("ё", "е")


def match_groups(text: str, rules: dict[str, list[list[str]]]) -> set[str]:
    padded = " " + " ".join(WORD.findall(text)) + " "
    return {
        key for key, groups in rules.items()
        if all(any(" " + token in padded for token in group) for group in groups)
    }


def grams(text: str, stop: set[str]) -> set[str]:
    terms = set()
    for word in WORD.findall(normalized(text)):
        if word in stop:
            continue
        token = f"^{word}$"
        terms.update(token[i : i + 3] for i in range(len(token) - 2))
    return terms


def sample_rows(book: dict):
    for article in book["articles"]:
        for lang in LANGUAGES:
            for question in article[lang]["examples"]:
                yield article["id"], question


def load_book() -> dict:
    return json.loads((DOCS / "handbook.json").read_text(encoding="utf-8"))


class SupportDesk:
    def __init__(self) -> None:
        self.book = load_book()
        index = json.loads((DOCS / "weights.json").read_text(encoding="utf-8"))
        if index["revision"] != self.book["revision"]:
            raise ValueError("Rebuild the handbook index with python -m scripts.index_handbook")
        self.stop = set(self.book["stop"])
        self.weights = index["idf"]
        self.unseen = max(self.weights.values())
        self.articles = {a["id"]: a for a in self.book["articles"]}
        self.samples = [(key, self._vector(example)) for key, example in sample_rows(self.book)]

    def _vector(self, text: str) -> dict[str, float]:
        features = grams(text, self.stop)
        norm = math.sqrt(sum(self.weights.get(key, self.unseen) ** 2 for key in sorted(features))) or 1.0
        return {key: self.weights[key] / norm for key in features if key in self.weights}

    def _rank(self, text: str) -> list[tuple[str, float]]:
        query = self._vector(text)
        best = dict.fromkeys(self.articles, 0.0)
        for key, example in self.samples:
            score = sum(value * query.get(term, 0.0) for term, value in example.items())
            best[key] = max(score, best[key])
        return sorted(best.items(), key=lambda row: -row[1])

    def _topics(self, text: str) -> set[str]:
        matches = match_groups(text, self.book["matches"])
        # A question about the cost of a courier also contains delivery vocabulary.
        if matches - {"shipping"}:
            matches.discard("shipping")
        if "refund" in matches:
            matches.discard("returns")
        return matches

    def resolve(self, text: str, lang: str = "ru") -> dict:
        if lang not in LANGUAGES or not 2 <= len(text.strip()) <= 500:
            raise ValueError("Expected a 2–500 character question and ru or en")
        base = {"lang": lang, "revision": self.book["revision"]}
        clean = normalized(text)
        if REFERENCE.search(clean) or any(term in clean for term in self.book["personal"]):
            return {**base, "route": "operator", "reason": "individual"}
        review = match_groups(clean, self.book["review"])
        if review:
            reason = "individual" if review & {"receipt_correction", "refund_status"} else "unknown"
            return {**base, "route": "operator", "reason": reason}
        parts = re.split(r"\s+(?:и|а|или|and|or)\s+|[?!;,.\n]+", clean)
        segments = [matches for part in parts if (matches := self._topics(part))]
        topics = set().union(*segments)
        if len(topics) > 1 and len(segments) > 1:
            return {**base, "route": "operator", "reason": "multiple"}
        candidates = self._topics(clean) | topics
        ranking = [(key, score) for key, score in self._rank(clean) if key in candidates]
        if not ranking or ranking[0][1] < self.book["min_similarity"]:
            return {**base, "route": "operator", "reason": "unknown"}
        key, similarity = ranking[0]
        if len(ranking) > 1 and similarity - ranking[1][1] < self.book["min_margin"]:
            return {**base, "route": "operator", "reason": "ambiguous"}
        entry = self.articles[key]
        source = entry[lang]
        return {
            **base,
            "route": "answer",
            "source": {"id": key, "section": entry["section"], "title": source["title"], "detail": source["detail"]},
            "answer": source["answer"],
            "similarity": round(min(1.0, similarity), 4),
        }
