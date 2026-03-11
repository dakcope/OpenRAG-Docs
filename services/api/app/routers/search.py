from fastapi import APIRouter, HTTPException, Query
from opensearchpy import exceptions as os_exceptions

from app.opensearch_client import get_opensearch_client

router = APIRouter()


def normalize_query(raw_query: str) -> str:
    query = raw_query.strip()
    if "*" in query or "?" in query:
        return query
    return f"{query}*"


@router.get("/search")
def search(
    q: str = Query(..., min_length=1),
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
):
    client = get_opensearch_client()
    normalized_q = normalize_query(q)
    from_offset = (page - 1) * size
    body = {
        "from": from_offset,
        "size": size,
        "sort": [{"_score": {"order": "desc"}}],
        "query": {
            "bool": {
                "must": [
                    {
                        "simple_query_string": {
                            "query": normalized_q,
                            "fields": ["anchors^5", "filename^2", "path^2", "content_text"],
                            "default_operator": "and",
                            "analyze_wildcard": True,
                        }
                    }
                ],
                "filter": [
                    {
                        "bool": {
                            "should": [
                                {"term": {"status": "INDEXED"}},
                                {"term": {"status.keyword": "INDEXED"}},
                            ],
                            "minimum_should_match": 1,
                        }
                    }
                ],
            }
        },
        "highlight": {"fields": {"content_text": {}}},
    }

    try:
        result = client.search(index="docs", body=body)
    except (os_exceptions.ConnectionError, os_exceptions.TransportError):
        raise HTTPException(status_code=503, detail="OpenSearch is unavailable")

    hits = []
    for hit in result.get("hits", {}).get("hits", []):
        source = hit.get("_source", {})
        item = {
            "doc_id": source.get("doc_id"),
            "filename": source.get("filename"),
            "path": source.get("path"),
            "score": hit.get("_score"),
        }
        highlight = hit.get("highlight", {}).get("content_text")
        if highlight:
            item["highlight"] = highlight
        hits.append(item)

    total = result.get("hits", {}).get("total", {})
    if isinstance(total, dict):
        total_value = int(total.get("value", 0))
    else:
        total_value = int(total or 0)

    return {"items": hits, "page": page, "size": size, "total": total_value}
