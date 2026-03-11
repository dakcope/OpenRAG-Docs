import re
from dataclasses import dataclass
from typing import Any

from opensearchpy import exceptions as os_exceptions
from sqlalchemy import or_, select

from app.db.models import Anchor
from app.opensearch_client import get_opensearch_client


@dataclass
class Source:
    doc_id: str
    filename: str
    path: str
    score: float
    snippets: list[str]


def normalize_query(raw_query: str) -> str:
    query = raw_query.strip()
    if "*" in query or "?" in query:
        return query
    return f"{query}*"


def normalize_snippet(text: str, max_len: int = 420) -> str:
    cleaned = re.sub(r"\[image:.*?\]", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\[bookmark:.*?\]", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) <= max_len:
        return cleaned
    trimmed = cleaned[:max_len]
    last_space = trimmed.rfind(" ")
    if last_space > 80:
        trimmed = trimmed[:last_space]
    return trimmed.rstrip()


def _dedupe_snippets(snippets: list[str], limit: int = 8) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for snippet in snippets:
        normalized = normalize_snippet(snippet)
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append(normalized)
        if len(result) >= limit:
            break
    return result


def _normalize_sources(sources: list[Source], max_total: int = 8, per_source: int = 3) -> None:
    seen: set[str] = set()
    total = 0
    for index, source in enumerate(sources):
        normalized_snippets: list[str] = []
        for snippet in source.snippets[:per_source]:
            normalized = normalize_snippet(snippet)
            if not normalized:
                continue
            key = normalized.lower()
            if key in seen:
                continue
            if total >= max_total:
                break
            seen.add(key)
            normalized_snippets.append(normalized)
            total += 1
        source.snippets = normalized_snippets
        if total >= max_total:
            for remaining in sources[index + 1 :]:
                remaining.snippets = []
            break


def _fallback_snippet(text: str, query: str) -> str:
    if not text:
        return ""
    lowered = text.lower()
    needle = query.lower().strip("*?")
    idx = lowered.find(needle) if needle else -1
    if idx < 0:
        return text[:300]
    start = max(0, idx - 120)
    end = min(len(text), idx + 180)
    return text[start:end]


def retrieve_sources(message: str, db, scope_doc_id: str | None, top_k: int = 5) -> list[Source]:
    client = get_opensearch_client()

    query_text = normalize_query(message)
    filters: list[dict[str, Any]] = [{"term": {"status": "INDEXED"}}]
    if scope_doc_id:
        filters.append({"term": {"doc_id": scope_doc_id}})

    body = {
        "size": top_k,
        "query": {
            "bool": {
                "must": [
                    {
                        "simple_query_string": {
                            "query": query_text,
                            "fields": ["anchors^5", "filename^2", "path^2", "content_text"],
                            "default_operator": "and",
                            "analyze_wildcard": True,
                        }
                    }
                ],
                "filter": filters,
            }
        },
        "highlight": {"fields": {"content_text": {}}},
    }

    try:
        result = client.search(index="docs", body=body)
    except (os_exceptions.ConnectionError, os_exceptions.TransportError) as exc:
        raise RuntimeError("opensearch_unavailable") from exc

    sources: list[Source] = []
    for hit in result.get("hits", {}).get("hits", []):
        source = hit.get("_source", {})
        highlight = hit.get("highlight", {}).get("content_text", [])
        snippets = highlight[:3]
        if not snippets:
            content_text = source.get("content_text") or ""
            fallback = _fallback_snippet(content_text, message)
            snippets = [fallback] if fallback else []
        sources.append(
            Source(
                doc_id=str(source.get("doc_id") or ""),
                filename=str(source.get("filename") or ""),
                path=str(source.get("path") or ""),
                score=float(hit.get("_score") or 0.0),
                snippets=snippets,
            )
        )

    return sources


def build_answer(message: str, sources: list[Source], db) -> dict:
    if not sources:
        suggestion = ""
        query = message.strip()
        if query:
            candidates = db.execute(
                select(Anchor.name)
                .where(or_(Anchor.name.ilike(f"%{query}%"), Anchor.synonyms.any(query)))
                .limit(5)
            ).scalars().all()
            if candidates:
                suggestion = f" Возможно, вы имели в виду: {', '.join(candidates)}."

        answer = (
            "По вашему запросу ничего не найдено в базе знаний. "
            "Попробуйте переформулировать запрос или добавьте якоря."
            + suggestion
        )
        return {"answer": answer, "citations": []}

    _normalize_sources(sources, max_total=8, per_source=3)

    all_snippets: list[str] = []
    for source in sources:
        all_snippets.extend(source.snippets)

    merged = _dedupe_snippets(all_snippets, limit=6)
    bullets = "\n".join([f"- {snippet}" for snippet in merged if snippet])
    answer = (
        "Здравствуйте! Я помогу с навигацией по базе знаний.\n"
        f"Нашёл {len(sources)} источников по запросу: {message}\n"
        "Коротко по найденному:\n"
        f"{bullets}\n"
        "Откройте источники ниже, чтобы посмотреть документ целиком."
    )

    return {
        "answer": answer,
        "citations": [source.__dict__ for source in sources],
    }
