from opensearchpy import OpenSearch

from app.settings import settings


def get_opensearch_client() -> OpenSearch:
    client_kwargs = {"hosts": [settings.OPENSEARCH_URL]}
    if settings.OPENSEARCH_USER and settings.OPENSEARCH_PASSWORD:
        client_kwargs["http_auth"] = (settings.OPENSEARCH_USER, settings.OPENSEARCH_PASSWORD)
    return OpenSearch(**client_kwargs)
