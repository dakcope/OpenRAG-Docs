import os
import signal
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from opensearchpy import OpenSearch
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from app.db import get_sessionmaker
from app.models import Anchor, Document, DocumentAnchor, DocumentContent

SUPPORTED_EXTENSIONS = {".docx", ".ppt", ".pptx", ".pdf"}
STOP_EVENT = threading.Event()


def iter_file_records(root: Path) -> list[dict]:
    records: list[dict] = []
    for file_path in root.rglob("*"):
        if not file_path.is_file():
            continue
        stat = file_path.stat()
        records.append(
            {
                "path": str(file_path.relative_to(root)),
                "filename": file_path.name,
                "size_bytes": int(stat.st_size),
                "mtime": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            }
        )
    return records



def _mtime_key(value: datetime | None) -> int | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return int(value.timestamp())


def _is_changed(document: Document, record: dict) -> bool:
    return document.size_bytes != record["size_bytes"] or _mtime_key(document.mtime) != _mtime_key(record["mtime"])


def run_discovery(docs_root: Path) -> tuple[int, int, int, int, int, list[str]]:
    records = iter_file_records(docs_root)
    found_count = len(records)
    session_factory = get_sessionmaker()

    inserted_count = 0
    updated_count = 0
    skipped_count = 0
    missing_count = 0
    missing_doc_ids: list[str] = []

    with session_factory() as session:
        path_to_record = {record["path"]: record for record in records}
        seen_paths = set(path_to_record.keys())

        all_documents = session.execute(select(Document)).scalars().all()
        existing_by_path = {document.path: document for document in all_documents}

        for record in path_to_record.values():
            existing = existing_by_path.get(record["path"])
            if existing is None:
                session.add(
                    Document(
                        doc_id=str(uuid.uuid4()),
                        path=record["path"],
                        filename=record["filename"],
                        size_bytes=record["size_bytes"],
                        mtime=record["mtime"],
                        status="DISCOVERED",
                    )
                )
                inserted_count += 1
                continue

            if _is_changed(existing, record) or existing.status == "MISSING":
                existing.filename = record["filename"]
                existing.size_bytes = record["size_bytes"]
                existing.mtime = record["mtime"]
                existing.status = "DISCOVERED"
                existing.updated_at = datetime.now(timezone.utc)
                updated_count += 1
            else:
                skipped_count += 1

        for document in all_documents:
            if document.path in seen_paths:
                continue
            if document.status != "MISSING":
                document.status = "MISSING"
                document.updated_at = datetime.now(timezone.utc)
                missing_count += 1
            missing_doc_ids.append(document.doc_id)

        session.commit()

    return found_count, inserted_count, updated_count, skipped_count, missing_count, missing_doc_ids


def extract_text_via_tika(file_path: Path, tika_url: str) -> str:
    if not file_path.exists() or not file_path.is_file():
        raise RuntimeError(f"file not found: {file_path}")

    endpoint = f"{tika_url.rstrip('/')}/tika"
    with file_path.open("rb") as file_obj:
        response = requests.put(
            endpoint,
            data=file_obj,
            headers={"Accept": "text/plain"},
            timeout=(5, 60),
        )
    response.raise_for_status()
    response.encoding = "utf-8"
    return response.text


def is_supported_extension(path_value: str) -> bool:
    return Path(path_value).suffix.lower() in SUPPORTED_EXTENSIONS


def run_extract(docs_root: Path, tika_url: str) -> tuple[int, int]:
    session_factory = get_sessionmaker()
    success_count = 0
    error_count = 0

    with session_factory() as session:
        document_ids = session.execute(
            select(Document.doc_id)
            .where(Document.status == "DISCOVERED")
            .order_by(Document.updated_at.asc())
        ).scalars().all()

        for doc_id in document_ids:
            try:
                document = session.get(Document, doc_id)
                if document is None or not is_supported_extension(document.path):
                    continue

                absolute_path = docs_root / Path(document.path)
                content_text = extract_text_via_tika(absolute_path, tika_url)
                content_row = session.execute(
                    select(DocumentContent).where(DocumentContent.doc_id == document.doc_id)
                ).scalar_one_or_none()

                if content_row is None:
                    session.add(
                        DocumentContent(
                            doc_id=document.doc_id,
                            content_text=content_text,
                            extracted_at=datetime.now(timezone.utc),
                        )
                    )
                else:
                    content_row.content_text = content_text
                    content_row.extracted_at = datetime.now(timezone.utc)

                document.status = "EXTRACTED"
                document.updated_at = datetime.now(timezone.utc)
                session.commit()
                success_count += 1
            except SQLAlchemyError as exc:
                session.rollback()
                error_count += 1
                print(f"error: db extract failed doc_id={doc_id}: {str(exc)[:200]}")
                try:
                    session.execute(
                        update(Document)
                        .where(Document.doc_id == doc_id)
                        .values(status="ERROR", updated_at=datetime.now(timezone.utc))
                    )
                    session.commit()
                except SQLAlchemyError:
                    session.rollback()
            except Exception as exc:
                session.rollback()
                error_count += 1
                print(f"error: extract failed doc_id={doc_id}: {str(exc)[:200]}")
                try:
                    session.execute(
                        update(Document)
                        .where(Document.doc_id == doc_id)
                        .values(status="ERROR", updated_at=datetime.now(timezone.utc))
                    )
                    session.commit()
                except SQLAlchemyError:
                    session.rollback()

    return success_count, error_count


def get_opensearch_client() -> OpenSearch:
    opensearch_url = os.getenv("OPENSEARCH_URL", "http://opensearch:9200")
    opensearch_user = os.getenv("OPENSEARCH_USER")
    opensearch_password = os.getenv("OPENSEARCH_PASSWORD")
    kwargs = {"hosts": [opensearch_url]}
    if opensearch_user and opensearch_password:
        kwargs["http_auth"] = (opensearch_user, opensearch_password)
    return OpenSearch(**kwargs)


def ensure_docs_index(client: OpenSearch) -> None:
    mappings = {
        "properties": {
            "doc_id": {"type": "keyword"},
            "path": {"type": "keyword"},
            "filename": {
                "type": "text",
                "fields": {"keyword": {"type": "keyword"}},
            },
            "content_text": {"type": "text"},
            "anchors": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
            "status": {"type": "keyword"},
            "updated_at": {"type": "date"},
        }
    }

    if not client.indices.exists(index="docs"):
        client.indices.create(index="docs", body={"mappings": mappings})
        return

    client.indices.put_mapping(index="docs", body=mappings)


def sync_missing_documents(client: OpenSearch, missing_doc_ids: list[str]) -> tuple[int, int]:
    deleted_count = 0
    error_count = 0
    for doc_id in missing_doc_ids:
        try:
            client.delete(index="docs", id=doc_id, ignore=[404], refresh=False)
            deleted_count += 1
        except Exception as exc:
            error_count += 1
            print(f"error: remove missing from index failed doc_id={doc_id}: {str(exc)[:200]}")
    return deleted_count, error_count


def run_index(client: OpenSearch, reindex: bool = False) -> tuple[int, int]:
    session_factory = get_sessionmaker()
    indexed_count = 0
    error_count = 0

    with session_factory() as session:
        if reindex:
            document_ids = session.execute(
                select(Document.doc_id)
                .join(DocumentContent, DocumentContent.doc_id == Document.doc_id)
                .order_by(Document.updated_at.asc())
            ).scalars().all()
        else:
            document_ids = session.execute(
                select(Document.doc_id)
                .join(DocumentContent, DocumentContent.doc_id == Document.doc_id)
                .where(Document.status == "EXTRACTED")
                .order_by(Document.updated_at.asc())
            ).scalars().all()

        for doc_id in document_ids:
            try:
                row = session.execute(
                    select(Document, DocumentContent)
                    .join(DocumentContent, DocumentContent.doc_id == Document.doc_id)
                    .where(Document.doc_id == doc_id)
                ).one_or_none()

                if row is None:
                    continue

                document, content = row
                anchors = session.execute(
                    select(Anchor.name)
                    .join(DocumentAnchor, DocumentAnchor.anchor_id == Anchor.anchor_id)
                    .where(DocumentAnchor.doc_id == document.doc_id)
                ).scalars().all()
                payload = {
                    "doc_id": document.doc_id,
                    "path": str(document.path),
                    "filename": str(document.filename),
                    "content_text": content.content_text,
                    "anchors": anchors,
                    "status": "INDEXED",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                client.update(
                    index="docs",
                    id=document.doc_id,
                    body={"doc": payload, "doc_as_upsert": True},
                    refresh=False,
                )
                document.status = "INDEXED"
                document.updated_at = datetime.now(timezone.utc)
                session.commit()
                indexed_count += 1
            except SQLAlchemyError as exc:
                session.rollback()
                error_count += 1
                print(f"error: db index failed doc_id={doc_id}: {str(exc)[:200]}")
            except Exception as exc:
                session.rollback()
                error_count += 1
                print(f"error: index failed doc_id={doc_id}: {str(exc)[:200]}")

    return indexed_count, error_count


def pipeline_run(docs_root: Path, tika_url: str, client: OpenSearch, reindex: bool) -> dict:
    ensure_docs_index(client)

    files_found, inserted_new, updated_existing, skipped_unchanged, missing_count, missing_doc_ids = run_discovery(
        docs_root
    )
    removed_from_index, remove_errors = sync_missing_documents(client, missing_doc_ids)
    extract_success, extract_errors = run_extract(docs_root, tika_url)
    indexed, index_errors = run_index(client, reindex=reindex)

    return {
        "found": files_found,
        "inserted": inserted_new,
        "updated": updated_existing,
        "skipped": skipped_unchanged,
        "missing": missing_count,
        "removed_from_index": removed_from_index,
        "remove_index_errors": remove_errors,
        "extract_success": extract_success,
        "extract_errors": extract_errors,
        "indexed": indexed,
        "index_errors": index_errors,
    }


def _signal_handler(signum, _frame):
    print(f"signal_received={signum} action=shutdown")
    STOP_EVENT.set()


def _close_opensearch_client(client: OpenSearch):
    close_fn = getattr(client, "close", None)
    if callable(close_fn):
        close_fn()
        return
    transport = getattr(client, "transport", None)
    if transport is not None and hasattr(transport, "close"):
        transport.close()


def main() -> int:
    load_dotenv()
    docs_root = Path(os.getenv("DOCS_ROOT", "/data/docs"))
    tika_url = os.getenv("TIKA_URL", "http://tika:9998")
    opensearch_url = os.getenv("OPENSEARCH_URL", "http://opensearch:9200")
    reindex = os.getenv("REINDEX", "false").strip().lower() == "true"
    interval_seconds = int(os.getenv("WORKER_INTERVAL_SECONDS", "300"))
    run_once = os.getenv("WORKER_RUN_ONCE", "false").strip().lower() == "true"

    signal.signal(signal.SIGTERM, _signal_handler)
    signal.signal(signal.SIGINT, _signal_handler)

    print(f"DOCS_ROOT={docs_root}")
    print(f"TIKA_URL={tika_url}")
    print(f"OPENSEARCH_URL={opensearch_url}")
    print(f"REINDEX={str(reindex).lower()}")
    print(f"WORKER_INTERVAL_SECONDS={interval_seconds}")
    print(f"WORKER_RUN_ONCE={str(run_once).lower()}")

    if not docs_root.exists() or not docs_root.is_dir():
        print("warning: DOCS_ROOT is unavailable or not a directory")
        return 0

    client = get_opensearch_client()
    cycle = 0
    try:
        while not STOP_EVENT.is_set():
            cycle += 1
            cycle_started_at = datetime.now(timezone.utc)
            print(f"cycle_start={cycle} ts={cycle_started_at.isoformat()}")

            try:
                stats = pipeline_run(docs_root, tika_url, client, reindex=reindex)
            except Exception as exc:
                print(f"error: worker pipeline failed: {exc}")
                if run_once:
                    return 1
                next_run = datetime.now(timezone.utc) + timedelta(seconds=interval_seconds)
                print(f"cycle_done={cycle} status=error next_run={next_run.isoformat()}")
                STOP_EVENT.wait(interval_seconds)
                continue

            print(
                "cycle_done="
                f"{cycle} status=ok found={stats['found']} inserted={stats['inserted']} "
                f"updated={stats['updated']} skipped={stats['skipped']} missing={stats['missing']} "
                f"removed_from_index={stats['removed_from_index']} extract_success={stats['extract_success']} "
                f"extract_errors={stats['extract_errors']} indexed={stats['indexed']} "
                f"index_errors={stats['index_errors']}"
            )

            if run_once:
                break

            next_run = datetime.now(timezone.utc) + timedelta(seconds=interval_seconds)
            print(f"next_run={next_run.isoformat()}")
            STOP_EVENT.wait(interval_seconds)
    finally:
        _close_opensearch_client(client)
        print("worker_shutdown=complete")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

