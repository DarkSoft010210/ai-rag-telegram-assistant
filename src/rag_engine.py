"""Lightweight RAG knowledge-base retriever with chunking, cosine TF-IDF scoring, and prompt guardrails."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

_TOKEN_RE = re.compile(r"[0-9a-zа-яё]{2,}", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    doc_id: str
    title: str
    text: str
    tokens: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RetrievalHit:
    chunk: DocumentChunk
    score: float


def tokenize(text: str) -> tuple[str, ...]:
    return tuple(_TOKEN_RE.findall(text.lower()))


def chunk_text(text: str, *, max_chars: int = 450, overlap: int = 60) -> list[str]:
    """Split a document into overlapping character-bounded chunks preserving sentence boundaries."""
    if max_chars < 1 or not 0 <= overlap < max_chars:
        raise ValueError("Expected max_chars > overlap >= 0")
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + max_chars)
        if end < len(cleaned):
            sentence = cleaned.rfind(". ", start, end)
            lower = start + max(max_chars // 2, overlap)
            split_at = sentence if sentence >= lower else cleaned.rfind(" ", start, end)
            if split_at >= lower:
                end = split_at + 1
        chunks.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(start + 1, end - overlap)
    return chunks


class KnowledgeBaseRAG:
    """In-memory TF-IDF cosine retriever designed for fast FAQ/docs grounding before LLM calls."""

    def __init__(self) -> None:
        self._chunks: list[DocumentChunk] = []
        self._doc_freq: Counter[str] = Counter()

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)

    def add_document(self, doc_id: str, title: str, content: str) -> int:
        pieces = chunk_text(content)
        for piece in pieces:
            toks = tokenize(f"{title} {piece}")
            self._chunks.append(DocumentChunk(doc_id=doc_id, title=title, text=piece, tokens=toks))
            for uniq in set(toks):
                self._doc_freq[uniq] += 1
        return len(pieces)

    def _idf(self, term: str) -> float:
        n = max(1, len(self._chunks))
        df = self._doc_freq.get(term, 0)
        return math.log((n + 1) / (df + 1)) + 1.0

    def _vector(self, tokens: tuple[str, ...]) -> dict[str, float]:
        counts = Counter(tokens)
        total = max(1, len(tokens))
        return {t: (c / total) * self._idf(t) for t, c in counts.items()}

    def search(self, query: str, *, top_k: int = 3, min_score: float = 0.08) -> list[RetrievalHit]:
        if top_k < 1:
            raise ValueError("top_k must be positive")
        q_tokens = tokenize(query)
        if not q_tokens or not self._chunks:
            return []
        q_vec = self._vector(q_tokens)
        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

        hits: list[RetrievalHit] = []
        for ch in self._chunks:
            c_vec = self._vector(ch.tokens)
            c_norm = math.sqrt(sum(v * v for v in c_vec.values())) or 1.0
            dot = sum(q_vec[t] * c_vec[t] for t in q_vec if t in c_vec)
            score = dot / (q_norm * c_norm)
            if score >= min_score:
                hits.append(RetrievalHit(chunk=ch, score=round(score, 4)))

        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:top_k]

    def build_grounded_prompt(self, question: str, *, top_k: int = 3) -> tuple[str, list[RetrievalHit]]:
        hits = self.search(question, top_k=top_k)
        if not hits:
            return (
                "No relevant knowledge-base entries found. Politely inform the user and offer human operator escalation.",
                [],
            )
        context = "\n\n".join(
            f"[{i + 1}] ({h.chunk.title}, score={h.score}): {h.chunk.text}"
            for i, h in enumerate(hits)
        )
        prompt = (
            "Answer strictly using the verified knowledge-base context below. "
            "If the answer is not in the context, state that clearly and offer to connect a manager.\n\n"
            f"Context:\n{context}\n\nUser Question: {question}"
        )
        return prompt, hits
