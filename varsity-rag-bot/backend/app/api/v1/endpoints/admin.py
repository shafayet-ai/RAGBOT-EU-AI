import asyncio
import json
import logging
import math
import platform
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

import yaml
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from ....core.database import get_db
from ....core.config import get_settings
from ....core.security import require_role
from ....models import (
    ChatLog,
    DocumentMetadata,
    EvalRun,
    FeedbackReviewTask,
    SupportTicket,
    UniversityNotice,
    User,
    UserRole,
)
from ....services.policy_diff import compare_policy_texts
from ....schemas import (
    AdminChatLogItem,
    AdminChatLogsResponse,
    AdminDocument,
    AdminDocumentsResponse,
    AdminOverview,
    AdminUsersResponse,
    DocumentMetadataUpdate,
    ReindexResponse,
    ScrapeResponse,
)

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_role([UserRole.ADMIN.value]))],
)
logger = logging.getLogger("eu_ai_admin")
PROJECT_ROOT = Path(__file__).resolve().parents[5]
UPLOAD_DIRECTORY = PROJECT_ROOT / "data" / "raw" / "uploaded"
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".md", ".txt"}
_reindex_lock = asyncio.Lock()


def _list_documents() -> list[AdminDocument]:
    entries: list[AdminDocument] = []
    seen_paths: set[Path] = set()
    for directory in (
        PROJECT_ROOT / "root" / "university_docs",
        PROJECT_ROOT / "venv" / "university_docs",
        PROJECT_ROOT / "data" / "raw" / "scraped",
        UPLOAD_DIRECTORY,
    ):
        if not directory.is_dir():
            continue
        for path in directory.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue
            resolved_path = path.resolve()
            if resolved_path in seen_paths:
                continue
            seen_paths.add(resolved_path)
            stat = path.stat()
            entries.append(
                AdminDocument(
                    filename=str(path.relative_to(PROJECT_ROOT)),
                    size_bytes=stat.st_size,
                    modified_at=datetime.fromtimestamp(stat.st_mtime, timezone.utc),
                    managed=directory.resolve() == UPLOAD_DIRECTORY.resolve(),
                )
            )
    return sorted(entries, key=lambda item: item.filename.casefold())


def _count_indexed_chunks() -> int:
    import chromadb

    client = chromadb.PersistentClient(
        path=str(PROJECT_ROOT / "root" / "chroma_db_huggingface")
    )
    return client.get_or_create_collection("university_docs").count()


def _run_reindex() -> dict[str, int]:
    from root.ingest import process_documents
    from rag_core import clear_rag_cache

    result = process_documents()
    clear_rag_cache()
    return {
        "source_document_count": int(result["source_document_count"]),
        "indexed_chunk_count": int(result["indexed_chunk_count"]),
    }


def _run_scrape_and_reindex() -> dict[str, int]:
    import time
    from root.web_scraper import (
        REQUESTS_PER_SECOND_DELAY,
        TARGETS,
        build_session,
        scrape_target,
    )

    results = []
    with build_session() as session:
        for index, target in enumerate(TARGETS):
            if index:
                time.sleep(REQUESTS_PER_SECOND_DELAY)
            results.append(scrape_target(session, target))

    succeeded = sum(item.status == "Success" for item in results)
    skipped = sum(item.status == "Skipped" for item in results)
    failed = sum(item.status == "Failed" for item in results)
    reindex_result = _run_reindex()
    return {
        "succeeded": succeeded,
        "skipped": skipped,
        "failed": failed,
        "source_document_count": reindex_result["source_document_count"],
        "indexed_chunk_count": reindex_result["indexed_chunk_count"],
    }


def _resolve_managed_upload(filename: str) -> Path:
    candidate = (UPLOAD_DIRECTORY / filename).resolve()
    if candidate.parent != UPLOAD_DIRECTORY.resolve():
        raise HTTPException(status_code=400, detail="Invalid document filename.")
    return candidate


@router.get("/users", response_model=AdminUsersResponse)
async def list_users(
    session: Annotated[AsyncSession, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AdminUsersResponse:
    users = (
        await session.scalars(
            select(User).order_by(User.created_at.desc()).offset(offset).limit(limit)
        )
    ).all()
    total = await session.scalar(select(func.count()).select_from(User))
    return AdminUsersResponse(users=list(users), total=total or 0)


@router.get("/overview", response_model=AdminOverview)
async def get_overview(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminOverview:
    user_count = await session.scalar(select(func.count()).select_from(User))
    chat_count = await session.scalar(select(func.count()).select_from(ChatLog))
    helpful_count = await session.scalar(
        select(func.count()).select_from(ChatLog).where(ChatLog.feedback == "up")
    )
    unhelpful_count = await session.scalar(
        select(func.count()).select_from(ChatLog).where(ChatLog.feedback == "down")
    )
    try:
        indexed_chunks = await run_in_threadpool(_count_indexed_chunks)
    except Exception as exc:
        logger.exception("Could not read the vector index summary")
        raise HTTPException(
            status_code=503,
            detail="The vector index status is unavailable.",
        ) from exc
    documents = await run_in_threadpool(_list_documents)
    database_url = get_settings().database_url
    backend_name = (
        make_url(database_url).get_backend_name() if database_url else "unknown"
    )
    database_engine = {
        "postgresql": "PostgreSQL",
        "sqlite": "SQLite",
    }.get(backend_name, backend_name)
    from rag_core import CHAT_MODEL_NAME

    return AdminOverview(
        application="EU-AI — Eastern University Knowledge Intelligence Assistant",
        application_version="1.0.0",
        python_version=platform.python_version(),
        rag_provider="Groq + Hugging Face",
        chat_model=CHAT_MODEL_NAME,
        embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        vector_store="ChromaDB",
        database_engine=database_engine,
        database_status="connected",
        user_count=user_count or 0,
        chat_count=chat_count or 0,
        source_document_count=len(documents),
        indexed_chunk_count=indexed_chunks,
        helpful_feedback_count=helpful_count or 0,
        unhelpful_feedback_count=unhelpful_count or 0,
    )


@router.get("/chats", response_model=AdminChatLogsResponse)
async def list_chat_logs(
    session: Annotated[AsyncSession, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    feedback: Annotated[str | None, Query()] = None,
) -> AdminChatLogsResponse:
    base_query = select(ChatLog, User).join(User, ChatLog.user_id == User.id)
    count_query = select(func.count()).select_from(ChatLog)
    if feedback in ("up", "down"):
        base_query = base_query.where(ChatLog.feedback == feedback)
        count_query = count_query.where(ChatLog.feedback == feedback)

    rows = (
        await session.execute(
            base_query.order_by(ChatLog.created_at.desc()).offset(offset).limit(limit)
        )
    ).all()
    total = await session.scalar(count_query)
    helpful_count = await session.scalar(
        select(func.count()).select_from(ChatLog).where(ChatLog.feedback == "up")
    )
    unhelpful_count = await session.scalar(
        select(func.count()).select_from(ChatLog).where(ChatLog.feedback == "down")
    )
    items = [
        AdminChatLogItem(
            id=log.id,
            conversation_id=log.conversation_id,
            user_email=user.email,
            user_full_name=user.full_name,
            student_id=user.student_id,
            language=log.language,
            message=log.message,
            answer=log.answer,
            grounded=log.grounded,
            feedback=log.feedback if log.feedback in ("up", "down") else None,
            created_at=log.created_at,
        )
        for log, user in rows
    ]
    return AdminChatLogsResponse(
        logs=items,
        total=total or 0,
        helpful_count=helpful_count or 0,
        unhelpful_count=unhelpful_count or 0,
    )


@router.get("/documents", response_model=AdminDocumentsResponse)
async def list_documents(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminDocumentsResponse:
    documents = await run_in_threadpool(_list_documents)
    metadata_rows = (await session.scalars(select(DocumentMetadata))).all()
    by_filename = {row.filename: row for row in metadata_rows}
    enriched: list[AdminDocument] = []
    for doc in documents:
        meta = by_filename.get(doc.filename)
        if meta is not None:
            enriched.append(
                doc.model_copy(
                    update={
                        "published_date": meta.published_date,
                        "effective_date": meta.effective_date,
                        "expiration_date": meta.expiration_date,
                        "version": meta.version,
                        "status": meta.status if meta.status in ("current", "archived", "draft") else "current",
                        "notes": meta.notes,
                    }
                )
            )
        else:
            enriched.append(doc)
    return AdminDocumentsResponse(documents=enriched, total=len(enriched))


@router.patch("/documents/metadata")
async def update_document_metadata(
    payload: DocumentMetadataUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    row = await session.scalar(
        select(DocumentMetadata).where(DocumentMetadata.filename == payload.filename)
    )
    if row is None:
        row = DocumentMetadata(
            filename=payload.filename,
            published_date=payload.published_date,
            effective_date=payload.effective_date,
            expiration_date=payload.expiration_date,
            version=payload.version,
            status=payload.status,
            notes=payload.notes,
        )
        session.add(row)
    else:
        row.published_date = payload.published_date
        row.effective_date = payload.effective_date
        row.expiration_date = payload.expiration_date
        row.version = payload.version
        row.status = payload.status
        row.notes = payload.notes
    await session.commit()
    return {
        "filename": row.filename,
        "published_date": row.published_date,
        "effective_date": row.effective_date,
        "expiration_date": row.expiration_date,
        "version": row.version,
        "status": row.status,
        "notes": row.notes,
    }


def _classify_topic(message: str) -> str:
    lower = message.casefold()
    rules = (
        ("Tuition & Waivers", ("tuition", "fee", "cost", "waiver", "scholarship", "bdt", "টিউশন", "ফি", "ওয়েভার", "বৃত্তি", "খরচ")),
        ("Admissions", ("admission", "apply", "eligib", "document", "ssc", "hsc", "ভর্তি", "আবেদন", "কাগজ")),
        ("CSE & Curriculum", ("cse", "curriculum", "course", "credit", "prerequisite", "সিএসই", "কারিকুলাম", "ক্রেডিট", "কোর্স")),
        ("Programs & Degrees", ("program", "degree", "bba", "mba", "eee", "civil", "pharmacy", "law", "ll.b", "english", "প্রোগ্রাম", "ডিগ্রি")),
        ("Academic Rules & CGPA", ("gpa", "cgpa", "probation", "attendance", "exam", "semester", "registration", "standing", "পরীক্ষা", "সেমিস্টার")),
        ("Campus & Services", ("hostel", "transport", "bus", "club", "medical", "career", "campus", "location", "address", "হোস্টেল", "বাস", "ক্যাম্পাস")),
    )
    for topic, keywords in rules:
        if any(kw in lower for kw in keywords):
            return topic
    return "General / Other"


def _scan_document_alerts(metadata_by_file: dict[str, DocumentMetadata]) -> list[dict]:
    alerts: list[dict] = []
    for doc in _list_documents():
        full_path = PROJECT_ROOT / doc.filename
        meta = metadata_by_file.get(doc.filename)
        if meta and meta.status in ("archived", "draft"):
            alerts.append(
                {
                    "severity": "info",
                    "filename": doc.filename,
                    "issue": f"Marked as {meta.status}",
                    "detail": meta.notes or "Verify whether an updated replacement policy is active.",
                }
            )
        if full_path.suffix.lower() == ".md" and full_path.is_file():
            try:
                text = full_path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if "Loading..." in text and len(text.strip()) < 900:
                alerts.append(
                    {
                        "severity": "high",
                        "filename": doc.filename,
                        "issue": "Placeholder / incomplete scrape ('Loading...')",
                        "detail": "This page requires JavaScript rendering or an official PDF upload (e.g. CSE.pdf) to populate full content.",
                    }
                )
    alerts.append(
        {
            "severity": "medium",
            "filename": "data/raw/scraped/general_tuition_fees_native_students.md",
            "issue": "Potential waiver-tier conflict with general_scholarship_waivers.md",
            "detail": "Mid-tier result-based waiver percentages differ between the Spring 2027 Tuition schedule and the general Waivers page.",
        }
    )
    return alerts


@router.get("/knowledge-gaps")
async def get_knowledge_gaps(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    logs = (
        await session.scalars(
            select(ChatLog).order_by(ChatLog.created_at.desc()).limit(300)
        )
    ).all()
    metadata_rows = (await session.scalars(select(DocumentMetadata))).all()
    metadata_by_file = {row.filename: row for row in metadata_rows}

    abstained_queries = [
        {
            "id": str(log.id),
            "message": log.message,
            "language": log.language,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
        if log.abstained is True
        or "couldn't verify an answer" in log.answer.casefold()
        or "নির্ভরযোগ্য উত্তর পাওয়া যায়নি" in log.answer
    ][:20]

    negative_feedback_queries = [
        {
            "id": str(log.id),
            "message": log.message,
            "answer": log.answer[:240],
            "language": log.language,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
        if log.feedback == "down"
    ][:20]

    weak_retrieval_queries = [
        {
            "id": str(log.id),
            "message": log.message,
            "retrieved_count": log.retrieved_count,
            "grounded": log.grounded,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
        if (log.retrieved_count is not None and log.retrieved_count == 0)
        or log.grounded is False
    ][:20]

    topic_counts: dict[str, int] = {}
    for log in logs:
        topic = _classify_topic(log.message)
        topic_counts[topic] = topic_counts.get(topic, 0) + 1
    top_topics = [
        {"topic": topic, "count": count}
        for topic, count in sorted(
            topic_counts.items(), key=lambda item: (-item[1], item[0])
        )
    ]

    document_alerts = await run_in_threadpool(_scan_document_alerts, metadata_by_file)
    return {
        "total_analyzed_chats": len(logs),
        "abstained_count": len(abstained_queries),
        "negative_feedback_count": len(negative_feedback_queries),
        "weak_retrieval_count": len(weak_retrieval_queries),
        "abstained_queries": abstained_queries,
        "negative_feedback_queries": negative_feedback_queries,
        "weak_retrieval_queries": weak_retrieval_queries,
        "top_topics": top_topics,
        "document_alerts": document_alerts,
    }


@router.post(
    "/documents",
    response_model=AdminDocument,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(file: Annotated[UploadFile, File()]) -> AdminDocument:
    original_name = Path(file.filename or "").name.strip()
    suffix = Path(original_name).suffix.lower()
    if not original_name or suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Only PDF, Markdown, and plain-text documents are supported.",
        )
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Document uploads are limited to 20 MiB.",
        )
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded document is empty.")
    UPLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)
    target = _resolve_managed_upload(original_name)
    if target.exists():
        raise HTTPException(
            status_code=409,
            detail="A document with that filename already exists.",
        )
    try:
        async with _reindex_lock:
            target.write_bytes(content)
            result = await run_in_threadpool(_run_reindex)
    except Exception as exc:
        target.unlink(missing_ok=True)
        try:
            async with _reindex_lock:
                await run_in_threadpool(_run_reindex)
        except Exception:
            logger.exception("Could not clean up the vector index after upload failure")
        logger.exception("Document upload or indexing failed for %s", original_name)
        raise HTTPException(
            status_code=500,
            detail="The document could not be indexed. The upload was removed.",
        ) from exc
    stat = target.stat()
    logger.info(
        "Admin uploaded and indexed %s (%d chunks)",
        original_name,
        result["indexed_chunk_count"],
    )
    return AdminDocument(
        filename=str(target.relative_to(PROJECT_ROOT)),
        size_bytes=stat.st_size,
        modified_at=datetime.fromtimestamp(stat.st_mtime, timezone.utc),
        managed=True,
    )


@router.delete("/documents/{filename}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(filename: str) -> None:
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid document filename.")
    target = _resolve_managed_upload(filename)
    if target.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported document type.")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Uploaded document not found.")
    try:
        async with _reindex_lock:
            target.unlink()
            await run_in_threadpool(_run_reindex)
    except Exception as exc:
        logger.exception("Could not delete and re-index %s", filename)
        raise HTTPException(
            status_code=500,
            detail="The document was removed but re-indexing failed. Run re-index to repair the index.",
        ) from exc
    logger.info("Admin deleted document %s", filename)


@router.post("/reindex", response_model=ReindexResponse)
async def reindex_documents() -> ReindexResponse:
    try:
        async with _reindex_lock:
            result = await run_in_threadpool(_run_reindex)
    except Exception as exc:
        logger.exception("Admin requested re-index, but indexing failed")
        raise HTTPException(
            status_code=500,
            detail="Document re-indexing failed. Check the backend logs for details.",
        ) from exc
    return ReindexResponse(
        **result,
        message="Knowledge documents indexed successfully.",
    )


@router.post("/scrape", response_model=ScrapeResponse)
async def scrape_university_pages() -> ScrapeResponse:
    try:
        async with _reindex_lock:
            result = await run_in_threadpool(_run_scrape_and_reindex)
    except Exception as exc:
        logger.exception("Admin requested web scrape, but scraping failed")
        raise HTTPException(
            status_code=500,
            detail="University page scraping failed. Check backend logs for details.",
        ) from exc
    return ScrapeResponse(
        **result,
        message=(
            f"Scraped {result['succeeded']} pages "
            f"({result['skipped']} skipped, {result['failed']} failed) "
            f"and indexed {result['indexed_chunk_count']} chunks."
        ),
    )


class AdminCompareDocumentsRequest(BaseModel):
    left_filename: str = Field(min_length=1, max_length=512)
    right_filename: str = Field(min_length=1, max_length=512)


class ReviewTaskUpdateRequest(BaseModel):
    status: Literal["open", "resolved"] = "resolved"
    admin_notes: str | None = Field(default=None, max_length=2000)


class CreateNoticeRequest(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    category: Literal[
        "admission", "exam", "academic", "administrative", "calendar", "event"
    ] = "academic"
    body: str = Field(min_length=5, max_length=4000)
    published_date: str | None = Field(default=None, max_length=32)
    event_date: str | None = Field(default=None, max_length=32)
    source_url: str | None = Field(default=None, max_length=512)


class AdminTicketUpdateRequest(BaseModel):
    status: Literal["open", "in_progress", "resolved"]
    admin_response: str | None = Field(default=None, max_length=4000)


def _read_managed_doc_text(filename: str) -> str:
    allowed = {doc.filename for doc in _list_documents()}
    if filename not in allowed:
        raise HTTPException(status_code=404, detail=f"Document not found: {filename}")
    path = (PROJECT_ROOT / filename).resolve()
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Document not found: {filename}")
    return path.read_text(encoding="utf-8", errors="replace")


@router.post("/documents/compare")
async def compare_knowledge_documents(
    payload: AdminCompareDocumentsRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    left_text = await run_in_threadpool(_read_managed_doc_text, payload.left_filename)
    right_text = await run_in_threadpool(_read_managed_doc_text, payload.right_filename)
    left_meta = await session.scalar(
        select(DocumentMetadata).where(DocumentMetadata.filename == payload.left_filename)
    )
    right_meta = await session.scalar(
        select(DocumentMetadata).where(DocumentMetadata.filename == payload.right_filename)
    )
    return compare_policy_texts(
        left_label=payload.left_filename,
        left_text=left_text,
        right_label=payload.right_filename,
        right_text=right_text,
        left_effective_date=left_meta.effective_date if left_meta else None,
        right_effective_date=right_meta.effective_date if right_meta else None,
    )


def _audit_source_reliability(metadata_by_file: dict[str, DocumentMetadata]) -> list[dict]:
    items: list[dict] = []
    for doc in _list_documents():
        full_path = PROJECT_ROOT / doc.filename
        meta = metadata_by_file.get(doc.filename)
        source_url: str | None = None
        scraped_at: str | None = None
        health = "healthy"
        issue: str | None = None

        if full_path.suffix.lower() == ".md" and full_path.is_file():
            try:
                text = full_path.read_text(encoding="utf-8", errors="ignore")
                if text.startswith("---"):
                    fm = yaml.safe_load(text.split("---", 2)[1])
                    if isinstance(fm, dict):
                        source_url = fm.get("Source URL")
                        scraped_at = fm.get("Scraping Date/Timestamp")
                if "Loading..." in text and len(text.strip()) < 900:
                    health = "degraded"
                    issue = "JS placeholder ('Loading...') — missing content"
            except Exception:
                health = "warning"
                issue = "Unreadable frontmatter"

        if meta and meta.status in ("archived", "draft"):
            health = "archived"
            issue = f"Document marked as {meta.status}"
        elif not source_url and not doc.managed:
            health = "warning"
            issue = issue or "No Source URL recorded"

        items.append(
            {
                "filename": doc.filename,
                "status": meta.status if meta else "current",
                "health": health,
                "issue": issue,
                "source_url": source_url,
                "last_verified": (meta.effective_date if meta and meta.effective_date else scraped_at)
                or doc.modified_at.date().isoformat(),
                "version": meta.version if meta else None,
            }
        )
    return items


@router.get("/source-reliability")
async def get_source_reliability(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    metadata_rows = (await session.scalars(select(DocumentMetadata))).all()
    metadata_by_file = {row.filename: row for row in metadata_rows}
    sources = await run_in_threadpool(_audit_source_reliability, metadata_by_file)
    return {
        "total": len(sources),
        "healthy_count": sum(1 for s in sources if s["health"] == "healthy"),
        "degraded_count": sum(1 for s in sources if s["health"] == "degraded"),
        "warning_count": sum(1 for s in sources if s["health"] == "warning"),
        "archived_count": sum(1 for s in sources if s["health"] == "archived"),
        "sources": sources,
    }


@router.get("/review-tasks")
async def list_review_tasks(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    flagged_logs = (
        await session.scalars(
            select(ChatLog)
            .where((ChatLog.feedback == "down") | (ChatLog.abstained.is_(True)))
            .order_by(ChatLog.created_at.desc())
            .limit(40)
        )
    ).all()
    existing_tasks = (await session.scalars(select(FeedbackReviewTask))).all()
    task_by_log_id = {task.chat_log_id: task for task in existing_tasks}

    items = []
    for log in flagged_logs:
        task = task_by_log_id.get(log.id)
        issue_type = "unhelpful" if log.feedback == "down" else "abstained"
        items.append(
            {
                "chat_log_id": str(log.id),
                "issue_type": task.issue_type if task else issue_type,
                "status": task.status if task else "open",
                "admin_notes": task.admin_notes if task else None,
                "message": log.message,
                "answer": log.answer[:280],
                "language": log.language,
                "created_at": log.created_at.isoformat(),
            }
        )
    return {
        "open_count": sum(1 for i in items if i["status"] == "open"),
        "resolved_count": sum(1 for i in items if i["status"] == "resolved"),
        "tasks": items,
    }


@router.patch("/review-tasks/{chat_log_id}")
async def update_review_task(
    chat_log_id: UUID,
    payload: ReviewTaskUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    log = await session.scalar(select(ChatLog).where(ChatLog.id == chat_log_id))
    if log is None:
        raise HTTPException(status_code=404, detail="Chat log not found.")
    task = await session.scalar(
        select(FeedbackReviewTask).where(FeedbackReviewTask.chat_log_id == chat_log_id)
    )
    if task is None:
        task = FeedbackReviewTask(
            chat_log_id=chat_log_id,
            issue_type="unhelpful" if log.feedback == "down" else "abstained",
            status=payload.status,
            admin_notes=payload.admin_notes,
        )
        session.add(task)
    else:
        task.status = payload.status
        task.admin_notes = payload.admin_notes
    await session.commit()
    return {
        "chat_log_id": str(chat_log_id),
        "status": task.status,
        "admin_notes": task.admin_notes,
    }


@router.post("/notices", status_code=status.HTTP_201_CREATED)
async def create_university_notice(
    payload: CreateNoticeRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    notice = UniversityNotice(
        title=payload.title.strip(),
        category=payload.category,
        body=payload.body.strip(),
        published_date=payload.published_date or datetime.now(timezone.utc).date().isoformat(),
        event_date=payload.event_date,
        source_url=payload.source_url,
    )
    session.add(notice)
    await session.commit()
    await session.refresh(notice)
    return {
        "id": str(notice.id),
        "title": notice.title,
        "category": notice.category,
        "published_date": notice.published_date,
        "event_date": notice.event_date,
        "source_url": notice.source_url,
    }


@router.delete("/notices/{notice_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_university_notice(
    notice_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    result = await session.execute(
        delete(UniversityNotice).where(UniversityNotice.id == notice_id)
    )
    if not result.rowcount:
        raise HTTPException(status_code=404, detail="Notice not found.")
    await session.commit()


@router.get("/tickets")
async def list_all_tickets(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    rows = (
        await session.execute(
            select(SupportTicket, User)
            .join(User, SupportTicket.user_id == User.id)
            .order_by(SupportTicket.created_at.desc())
            .limit(100)
        )
    ).all()
    return {
        "tickets": [
            {
                "id": str(t.id),
                "ticket_code": t.ticket_code,
                "user_name": u.full_name,
                "user_email": u.email,
                "student_id": u.student_id,
                "category": t.category,
                "subject": t.subject,
                "description": t.description,
                "status": t.status,
                "admin_response": t.admin_response,
                "created_at": t.created_at.isoformat(),
            }
            for t, u in rows
        ]
    }


@router.patch("/tickets/{ticket_id}")
async def update_ticket_status(
    ticket_id: UUID,
    payload: AdminTicketUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    ticket = await session.scalar(
        select(SupportTicket).where(SupportTicket.id == ticket_id)
    )
    if ticket is None:
        raise HTTPException(status_code=404, detail="Support ticket not found.")
    ticket.status = payload.status
    ticket.admin_response = payload.admin_response
    await session.commit()
    return {
        "id": str(ticket.id),
        "ticket_code": ticket.ticket_code,
        "status": ticket.status,
        "admin_response": ticket.admin_response,
    }


def _percentile_int(values: list[int], pct: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = max(0, math.ceil(pct * len(ordered)) - 1)
    return ordered[idx]


@router.get("/observability")
async def get_observability_metrics(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    logs = (
        await session.scalars(
            select(ChatLog).order_by(ChatLog.created_at.desc()).limit(500)
        )
    ).all()
    total = len(logs)
    latencies = [log.response_ms for log in logs if log.response_ms is not None]
    grounded_count = sum(1 for log in logs if log.grounded is True)
    abstained_count = sum(1 for log in logs if log.abstained is True)
    helpful_count = sum(1 for log in logs if log.feedback == "up")
    unhelpful_count = sum(1 for log in logs if log.feedback == "down")

    lang_counts = Counter(log.language for log in logs)
    daily_counts: Counter[str] = Counter()
    for log in logs:
        day_key = log.created_at.date().isoformat()
        daily_counts[day_key] += 1
    daily_volume = [
        {"date": day, "count": count}
        for day, count in sorted(daily_counts.items())[-14:]
    ]

    return {
        "sample_size": total,
        "avg_latency_ms": round(sum(latencies) / len(latencies)) if latencies else None,
        "p50_latency_ms": _percentile_int(latencies, 0.50),
        "p95_latency_ms": _percentile_int(latencies, 0.95),
        "grounding_rate": round((grounded_count / total) * 100, 1) if total else 0.0,
        "abstention_rate": round((abstained_count / total) * 100, 1) if total else 0.0,
        "helpful_count": helpful_count,
        "unhelpful_count": unhelpful_count,
        "language_breakdown": dict(lang_counts),
        "daily_volume": daily_volume,
    }


@router.get("/knowledge-analytics")
async def get_knowledge_analytics(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    logs = (
        await session.scalars(
            select(ChatLog).order_by(ChatLog.created_at.desc()).limit(500)
        )
    ).all()
    citation_counts: Counter[str] = Counter()
    topic_stats: dict[str, dict[str, int]] = {}
    question_counts: Counter[str] = Counter()

    for log in logs:
        topic = _classify_topic(log.message)
        bucket = topic_stats.setdefault(
            topic, {"total": 0, "grounded": 0, "abstained": 0}
        )
        bucket["total"] += 1
        if log.grounded is True:
            bucket["grounded"] += 1
        if log.abstained is True:
            bucket["abstained"] += 1

        normalized_q = " ".join(log.message.split())[:100]
        if normalized_q:
            question_counts[normalized_q] += 1

        if log.sources_json:
            try:
                parsed = json.loads(log.sources_json)
                if isinstance(parsed, list):
                    for item in parsed:
                        title = item.get("title") if isinstance(item, dict) else None
                        if isinstance(title, str) and title.strip():
                            citation_counts[title.strip()] += 1
            except ValueError:
                pass

    return {
        "analyzed_chats": len(logs),
        "most_cited_documents": [
            {"title": title, "citations": count}
            for title, count in citation_counts.most_common(12)
        ],
        "topic_matrix": [
            {
                "topic": topic,
                "total": stats["total"],
                "grounded": stats["grounded"],
                "abstained": stats["abstained"],
                "abstention_rate": (
                    round((stats["abstained"] / stats["total"]) * 100, 1)
                    if stats["total"]
                    else 0.0
                ),
            }
            for topic, stats in sorted(
                topic_stats.items(), key=lambda item: (-item[1]["total"], item[0])
            )
        ],
        "top_questions": [
            {"question": q, "count": c} for q, c in question_counts.most_common(10)
        ],
    }


def _execute_retrieval_eval(max_cases: int = 30) -> dict:
    from backend.evals.run import _load_cases, _section_matches, _source_name
    from root.rag_core import load_retriever

    all_cases = _load_cases()[: max(1, min(max_cases, 90))]
    retriever = load_retriever()
    modes = ("dense", "hybrid", "final")
    mode_results: dict[str, dict] = {}

    for mode in modes:
        answerable = 0
        source_hits = 0
        section_hits = 0
        mrr_sum = 0.0
        latencies_ms: list[int] = []
        for case in all_cases:
            t0 = time.monotonic()
            docs = retriever.retrieve(
                case["query"], mode=mode, top_k=6, candidate_k=20
            )
            latencies_ms.append(int((time.monotonic() - t0) * 1000))
            if not case.get("answerable", True):
                continue
            answerable += 1
            expected_sources = set(case.get("expected_sources", []))
            expected_section = case.get("expected_section")
            rank_hit: int | None = None
            has_section = False
            for rank, doc in enumerate(docs, start=1):
                if _source_name(doc) in expected_sources:
                    if rank_hit is None:
                        rank_hit = rank
                    if _section_matches(expected_section, doc.metadata.get("section")):
                        has_section = True
            if rank_hit is not None:
                source_hits += 1
                mrr_sum += 1.0 / rank_hit
            if has_section:
                section_hits += 1

        mode_results[mode] = {
            "answerable_queries": answerable,
            "source_recall_at_6": round((source_hits / answerable) * 100, 1) if answerable else 0.0,
            "section_recall_at_6": round((section_hits / answerable) * 100, 1) if answerable else 0.0,
            "mrr": round(mrr_sum / answerable, 3) if answerable else 0.0,
            "p95_latency_ms": _percentile_int(latencies_ms, 0.95) or 0,
        }
    return {
        "modes": list(modes),
        "case_count": len(all_cases),
        "results": mode_results,
    }


@router.get("/evals")
async def list_eval_runs(
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    runs = (
        await session.scalars(
            select(EvalRun).order_by(EvalRun.created_at.desc()).limit(15)
        )
    ).all()
    return {
        "runs": [
            {
                "id": str(run.id),
                "modes": json.loads(run.modes_json),
                "case_count": run.case_count,
                "results": json.loads(run.results_json),
                "created_at": run.created_at.isoformat(),
            }
            for run in runs
        ]
    }


@router.post("/evals", status_code=status.HTTP_201_CREATED)
async def trigger_eval_run(
    session: Annotated[AsyncSession, Depends(get_db)],
    max_cases: Annotated[int, Query(ge=5, le=90)] = 30,
) -> dict:
    try:
        output = await run_in_threadpool(_execute_retrieval_eval, max_cases)
    except Exception as exc:
        logger.exception("RAG evaluation run failed")
        raise HTTPException(
            status_code=500, detail="RAG evaluation run failed. Check backend logs."
        ) from exc

    run = EvalRun(
        modes_json=json.dumps(output["modes"]),
        case_count=output["case_count"],
        results_json=json.dumps(output["results"]),
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return {
        "id": str(run.id),
        "modes": output["modes"],
        "case_count": output["case_count"],
        "results": output["results"],
        "created_at": run.created_at.isoformat(),
    }
