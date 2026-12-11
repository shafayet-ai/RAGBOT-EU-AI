import asyncio
import json
import logging
import os
import re
import sys
import time
import unicodedata
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

import yaml
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from groq import APIConnectionError, APIStatusError, RateLimitError
from langchain_core.documents import Document
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAG_ROOT = PROJECT_ROOT / "root"
sys.path.insert(0, str(RAG_ROOT))

load_dotenv(PROJECT_ROOT / "backend" / ".env")
load_dotenv(RAG_ROOT / ".env")

from rag_core import load_rag_chain, load_retriever  # noqa: E402

from .api.v1.router import router as api_router  # noqa: E402
from .core.database import dispose_database, get_db  # noqa: E402
from .core.rate_limit import chat_rate_limiter, client_key  # noqa: E402
from .core.security import get_current_user  # noqa: E402
from .models import ChatLog, User  # noqa: E402
from .schemas import (  # noqa: E402
    AnswerExplanation,
    ChatRequest,
    ChatResponse,
    Citation,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationMessage,
    ConversationSummary,
    FeedbackRequest,
    FeedbackResponse,
    VerifiedClaimExplanation,
)
from rag_retrieval import (  # noqa: E402
    classify_query_intent,
    detect_query_language,
    evidence_id,
    expand_query_for_location,
)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("eu_ai_api")

_FALLBACK_STOPWORDS = {
    "a",
    "about",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "could",
    "do",
    "does",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "me",
    "of",
    "on",
    "or",
    "please",
    "show",
    "tell",
    "the",
    "this",
    "to",
    "what",
    "when",
    "where",
    "which",
    "who",
    "with",
    "you",
}
async def _warmup_rag() -> None:
    try:
        await asyncio.to_thread(load_retriever)
        logger.info("RAG retriever and embedding model preloaded.")
    except Exception:
        logger.warning("Background RAG warmup skipped or failed.", exc_info=True)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    warmup_task: asyncio.Task[None] | None = None
    if (
        os.getenv("SKIP_RAG_WARMUP") != "1"
        and "unittest" not in sys.modules
        and "pytest" not in sys.modules
    ):
        warmup_task = asyncio.create_task(_warmup_rag())
    try:
        yield
    finally:
        if warmup_task is not None and not warmup_task.done():
            warmup_task.cancel()
        await dispose_database()


app = FastAPI(
    title="EU-AI — Eastern University Knowledge Intelligence Assistant",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv(
            "FRONTEND_ORIGINS", "http://localhost:3000"
        ).split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(api_router)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response

def _citation_from_document(
    document: Document, citation_number: int = 0
) -> Citation:
    source_value = document.metadata.get("source", "")
    source_path = Path(source_value) if source_value else None
    metadata: dict = {}
    if source_path and source_path.is_file() and source_path.suffix.lower() == ".md":
        try:
            source_text = source_path.read_text(encoding="utf-8")
            if source_text.startswith("---"):
                frontmatter = source_text.split("---", 2)[1]
                loaded_metadata = yaml.safe_load(frontmatter)
                if isinstance(loaded_metadata, dict):
                    metadata = loaded_metadata
        except (OSError, yaml.YAMLError):
            logger.warning("Could not read citation metadata from %s", source_path)

    page = document.metadata.get("page")
    title = (
        document.metadata.get("document_title")
        or metadata.get("Document Title")
        or (source_path.stem if source_path else "University document")
    )
    url = document.metadata.get("source_url") or metadata.get("Source URL")
    section = document.metadata.get("section") or metadata.get("Section")
    published_at = (
        document.metadata.get("effective_date")
        or document.metadata.get("published_date")
        or document.metadata.get("scraped_at")
        or metadata.get("Effective Date")
        or metadata.get("Published Date")
        or metadata.get("Scraping Date/Timestamp")
    )
    doc_status = document.metadata.get("status") or metadata.get("Status")
    return Citation(
        evidence_id=evidence_id(document),
        citation_number=citation_number,
        title=str(title),
        url=url if isinstance(url, str) else None,
        page=page + 1 if isinstance(page, int) else None,
        section=str(section) if section is not None else None,
        published_at=str(published_at)[:10] if isinstance(published_at, str) and published_at.strip() else None,
        status=str(doc_status) if isinstance(doc_status, str) and doc_status.strip() else None,
        snippet=" ".join(document.page_content.split())[:360],
    )


def _run_rag(
    message: str, language: str, history: list[dict[str, str]] | None = None
) -> dict:
    answer_language = "বাংলা" if language == "bn" else "English"
    payload: dict[str, object] = {"input": message}
    if history:
        payload["history"] = history
    return load_rag_chain(answer_language).invoke(payload)


def _parse_stored_sources(sources_json: str | None) -> list[Citation]:
    if not sources_json:
        return []
    try:
        raw = json.loads(sources_json)
        if not isinstance(raw, list):
            return []
        return [Citation.model_validate(item) for item in raw]
    except (ValueError, TypeError):
        return []


def _is_greeting(message: str) -> bool:
    return bool(
        re.fullmatch(
            r"(?:hi|hello|hey|yo|salam|assalamu\s+alaikum|good\s+(?:morning|afternoon|evening)|how\s+are\s+(?:you|u)|হাই|হ্যালো|আসসালামু\s+আলাইকুম)"
            r"(?:\s+there)?[.!?]*",
            message.strip(),
            flags=re.IGNORECASE,
        )
    )


def _local_conversation_answer(message: str, language: str) -> str | None:
    normalized = re.sub(
        r"[^\w\u0980-\u09ff]+",
        " ",
        unicodedata.normalize("NFKC", message).casefold(),
    ).strip()
    bangla = language == "bn"

    if _is_greeting(message) or re.fullmatch(
        r"(?:how\s+(?:are|r)\s+(?:you|u)(?:\s+doing)?|how\s+s\s+it\s+going|hows\s+it\s+going|what\s+s\s+up|whats\s+up|kemon\s+(?:acho|achen|aso)|কেমন\s+(?:আছেন|আছো|আছ))",
        normalized,
    ):
        return (
            "হ্যালো! আমি ভালো আছি — আমি EU-AI, ইস্টার্ন ইউনিভার্সিটির সহকারী। ভর্তি, প্রোগ্রাম, টিউশন ফি বা ক্যাম্পাস সম্পর্কে কী জানতে চান?"
            if bangla
            else "Hi! I'm doing great — I'm EU-AI, your Eastern University assistant. How can I help you today?"
        )

    if re.fullmatch(
        r"(?:thanks|thank\s+(?:you|u)|thx|ty|tysm|ধন্যবাদ|অনেক\s+ধন্যবাদ)(?:\s+(?:so\s+much|a\s+lot))?",
        normalized,
    ):
        return (
            "আপনাকে স্বাগতম! ইস্টার্ন ইউনিভার্সিটি সম্পর্কে আর কোনো প্রশ্ন থাকলে জানাতে পারেন।"
            if bangla
            else "You're welcome! Let me know if you have any other questions about Eastern University."
        )

    if re.fullmatch(r"(?:bye|goodbye|see\s+(?:you|u)|বিদায়|আল্লাহ\s+হাফেজ)", normalized):
        return (
            "ভালো থাকবেন! প্রয়োজন হলে আবার জিজ্ঞাসা করবেন।"
            if bangla
            else "Goodbye! Feel free to come back anytime you have questions about Eastern University."
        )

    if re.search(
        r"\b(?:who\s+(?:are|r)\s+(?:you|u)|what\s+(?:are|r)\s+(?:you|u)|what\s+is\s+(?:your|ur)\s+name|whats\s+(?:your|ur)\s+name|tell\s+me\s+about\s+(?:yourself|urself)|introduce\s+(?:yourself|urself))\b"
        r"|(?:আপনি\s+কে|তুমি\s+কে|আপনার\s+নাম\s+ক[িী]|তোমার\s+নাম\s+ক[িী])",
        normalized,
    ):
        return (
            "আমি **EU-AI**, ইস্টার্ন ইউনিভার্সিটির বুদ্ধিমান তথ্য সহকারী। ভর্তি, প্রোগ্রাম, "
            "কারিকুলাম, টিউশন ফি, বৃত্তি/ওয়েভার, ক্যাম্পাস সেবা এবং আপনার আপলোড করা নথি নিয়ে "
            "সাহায্য করতে পারি। যাচাইকৃত তথ্য না পেলে আমি তা স্পষ্ট করে জানাব।"
            if bangla
            else "I'm **EU-AI**, Eastern University's knowledge assistant. I help students and applicants "
            "with verified information on admissions, academic programs, tuition & waivers, policies, "
            "and campus services. If I can't verify something from official sources, I'll say so rather than guess."
        )

    if re.search(
        r"\b(?:what\s+can\s+(?:you|u)\s+(?:do|help)|how\s+can\s+(?:you|u)\s+help|what\s+do\s+(?:you|u)\s+do|what\s+(?:features|things)\s+(?:do\s+)?(?:you|u)\s+(?:have|offer|support)|help\s+me|what\s+are\s+(?:your|ur)\s+capabilities)\b"
        r"|(?:আপনি\s+ক[িী]\s+করতে\s+পারেন|তুমি\s+ক[িী]\s+করতে\s+পারো?|ক[িী]ভাবে\s+সাহায্য\s+করতে\s+পারেন)",
        normalized,
    ):
        return (
            "আমি ইস্টার্ন ইউনিভার্সিটি সম্পর্কে আপনাকে যেভাবে সাহায্য করতে পারি:\n\n"
            "- **বিশ্ববিদ্যালয়ের তথ্য (RAG):** ভর্তি যোগ্যতা, প্রোগ্রাম, CSE কারিকুলাম, একাডেমিক নিয়ম, হোস্টেল ও পরিবহন (সূত্রসহ উত্তর)।\n"
            "- **ভর্তি যোগ্যতা ও টিউশন ক্যালকুলেটর:** বাম পাশের মেনু থেকে *Admission Checker* ও *Tuition Calculator* ব্যবহার করুন।\n"
            "- **একাডেমিক প্ল্যানার ও CGPA:** ক্রেডিট অগ্রগতি ও CGPA/স্ট্যান্ডিং হিসাব করুন।\n"
            "- **নিজের নথি থেকে প্রশ্ন (Ask Your Document):** PDF/DOCX/TXT সিলেবাস বা নোটিশ আপলোড করে প্রশ্ন করুন।\n"
            "- **স্টুডেন্ট হাব:** পরীক্ষার প্রস্তুতি (MCQ/স্টাডি প্ল্যান), টাইমটেবিল কনফ্লিক্ট চেক, অনুবাদ, রিসার্চ ও হেল্পডেস্ক টিকিট।"
            if bangla
            else "Here is what I can do for you as your **Eastern University Assistant**:\n\n"
            "- **Verified University Q&A:** Answer questions in English, Bangla, or Banglish about admissions, programs, tuition & waivers, academic policies, faculty, and campus services — with clickable source citations.\n"
            "- **Admission Checker & Tuition Calculator:** Check your admission eligibility and calculate transparent Spring 2027 BDT fees & waivers from the sidebar.\n"
            "- **Academic Planner & CGPA:** Track graduation credits, semesters remaining, CGPA, and EU's 2.50 academic standing threshold.\n"
            "- **Ask Your Document:** Upload your own PDF, DOCX, Markdown, or TXT syllabus/notes and ask questions with page references.\n"
            "- **Exam Prep & Student Hub:** Generate practice MCQs/study plans, manage your weekly timetable with conflict detection, translate English ↔ Bangla academic text, explore research topics, check verified notices, or submit a helpdesk ticket.\n\n"
            "Try asking something like *\"Which programs does Eastern University offer?\"* or *\"What are the CSE admission requirements?\"*!"
        )

    return None


def _fallback_terms(text: str) -> set[str]:
    tokens = re.findall(
        r"[\w\u0980-\u09ff]+",
        unicodedata.normalize("NFKC", text).casefold(),
    )
    terms: set[str] = set()
    for token in tokens:
        if token in _FALLBACK_STOPWORDS or len(token) < 2:
            continue
        if token.endswith("ies") and len(token) > 4:
            token = f"{token[:-3]}y"
        elif token.endswith("s") and len(token) > 4:
            token = token[:-1]
        terms.add(token)
    return terms


def _run_retrieval_fallback(message: str, language: str) -> dict | None:
    retrieval_query = expand_query_for_location(message)
    is_location_query = retrieval_query != message
    query_terms = _fallback_terms(retrieval_query)
    if not query_terms:
        return None

    documents = load_retriever().retrieve(
        retrieval_query,
        mode="final",
        top_k=5 if is_location_query else 3,
        candidate_k=30 if is_location_query else 20,
    )
    selected_documents: list[Document] = []
    excerpts: list[str] = []
    citation_order: list[str] = []
    for document in documents:
        identifier = evidence_id(document)
        if identifier in citation_order:
            continue
        content = document.page_content
        if content.startswith("---"):
            content = content.split("---", 2)[-1]
        segments = re.split(r"(?<=[.!?])\s+|[\r\n]+", content)
        ranked_segments = []
        for index, segment in enumerate(segments):
            overlap = query_terms.intersection(_fallback_terms(segment))
            if overlap:
                ranked_segments.append((len(overlap), index, segment))
        document_terms = _fallback_terms(content)
        if (
            not ranked_segments
            or len(query_terms.intersection(document_terms)) / len(query_terms) < 0.4
        ):
            continue
        ranked_segments.sort(key=lambda item: (-item[0], item[1]))
        excerpt = " ".join(
            segment.strip() for _, _, segment in ranked_segments[:2]
        )[:360]
        if excerpt:
            selected_documents.append(document)
            citation_order.append(identifier)
            excerpts.append(f"[{len(citation_order)}] {excerpt}")

    if not excerpts:
        return None

    notice = (
        "Groq is rate-limited, so I couldn't generate an answer. These are the "
        "most relevant source excerpts I could find:"
        if language != "bn"
        else "Groq-এর অনুরোধের সীমা পূর্ণ, তাই উত্তর তৈরি করা যায়নি। প্রাসঙ্গিক "
        "নথি থেকে পাওয়া অংশগুলো দেখুন:"
    )
    return {
        "input": message,
        "context": selected_documents,
        "answer": f"{notice}\n\n" + "\n\n".join(excerpts),
        "citation_order": citation_order,
        "grounded": False,
        "abstained": False,
        "input_language": language,
    }


@app.get("/api/v1/health")
async def health(
    session: AsyncSession = Depends(get_db),
) -> dict[str, int | str]:
    try:
        await session.execute(select(User.id).limit(0))
        await session.execute(select(ChatLog.id).limit(0))
    except SQLAlchemyError as exc:
        logger.exception("Authentication database health check failed")
        raise HTTPException(
            status_code=503,
            detail="The authentication database is unavailable.",
        ) from exc

    supported_extensions = {".pdf", ".md", ".txt"}
    directories = (
        PROJECT_ROOT / "root" / "university_docs",
        PROJECT_ROOT / "venv" / "university_docs",
        PROJECT_ROOT / "data" / "raw" / "scraped",
        PROJECT_ROOT / "data" / "raw" / "uploaded",
    )
    document_paths = {
        path.resolve()
        for directory in directories
        if directory.is_dir()
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in supported_extensions
    }
    document_count = len(document_paths)
    return {"status": "ok", "document_count": document_count}


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    http_request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ChatResponse:
    chat_rate_limiter.check(client_key(http_request, f"chat:{current_user.id}"))
    started_at = time.monotonic()

    resolved_language: str
    if request.language == "auto":
        detected = detect_query_language(request.message)
        resolved_language = "bn" if detected == "bn" else "en"
    else:
        resolved_language = request.language

    history_turns: list[dict[str, str]] = []
    if request.conversation_id is not None:
        previous_logs = (
            await session.scalars(
                select(ChatLog)
                .where(
                    ChatLog.conversation_id == request.conversation_id,
                    ChatLog.user_id == current_user.id,
                )
                .order_by(ChatLog.created_at.desc())
                .limit(4)
            )
        ).all()
        for log in reversed(previous_logs):
            history_turns.append({"role": "user", "content": log.message})
            history_turns.append({"role": "assistant", "content": log.answer})

    local_answer = _local_conversation_answer(request.message, resolved_language)
    if local_answer is not None:
        response = {
            "input": request.message,
            "context": [],
            "answer": local_answer,
            "grounded": False,
            "abstained": False,
            "input_language": resolved_language,
        }
    elif not os.getenv("GROQ_API_KEY"):
        raise HTTPException(
            status_code=503,
            detail="The RAG service is not configured with a Groq API key.",
        )
    else:
        try:
            response = await asyncio.to_thread(
                _run_rag, request.message.strip(), resolved_language, history_turns
            )
        except RateLimitError:
            logger.warning("Groq API rate limit reached")
            response = await asyncio.to_thread(
                _run_retrieval_fallback,
                request.message.strip(),
                resolved_language,
            )
            if response is None:
                response = {
                    "input": request.message,
                    "context": [],
                    "answer": (
                        "এই মুহূর্তে উত্তর তৈরি করা যাচ্ছে না, কারণ AI সেবার "
                        "ব্যবহারের সীমা পূর্ণ হয়েছে। উপলভ্য বিশ্ববিদ্যালয়-তথ্যেও "
                        "যাচাইকৃত উত্তর পাওয়া যায়নি, তাই অনুমান করছি না। কিছুক্ষণ "
                        "পরে আবার চেষ্টা করুন।"
                        if resolved_language == "bn"
                        else "I can't generate an answer right now because the AI "
                        "service has reached its usage limit. I also couldn't find "
                        "a verified answer in the available university sources, so "
                        "I won't guess. Please try again later."
                    ),
                    "citation_order": [],
                    "grounded": False,
                    "abstained": True,
                    "input_language": resolved_language,
                }
        except APIStatusError as exc:
            logger.exception("Groq request failed with HTTP %s", exc.status_code)
            status_code = (
                exc.status_code if exc.status_code in (401, 403, 503) else 502
            )
            detail = (
                f"Groq rejected the request (HTTP {exc.status_code}). Check the "
                "GROQ_API_KEY and configured chat model."
            )
            if exc.status_code == 404:
                detail = (
                    "The configured Groq chat model is unavailable to this account. "
                    "Choose an active model enabled for your Groq account."
                )
            if exc.status_code == 503:
                detail = "Groq is temporarily unavailable. Please try again shortly."
            raise HTTPException(
                status_code=status_code,
                detail=detail,
            ) from exc
        except APIConnectionError as exc:
            logger.exception("Could not connect to Groq")
            raise HTTPException(
                status_code=503,
                detail="Could not connect to Groq. Check the network and try again.",
            ) from exc
        except Exception as exc:
            logger.exception("Unexpected RAG failure")
            raise HTTPException(
                status_code=500,
                detail="An unexpected error occurred while searching university documents.",
            ) from exc

    conversation_id = request.conversation_id or uuid4()
    answer = response["answer"]
    retrieved_documents = response.get("context", [])
    documents_by_id = {evidence_id(document): document for document in retrieved_documents}
    if "citation_order" in response:
        citation_order = response["citation_order"]
    else:
        citation_order = list(documents_by_id)
    citations = [
        _citation_from_document(documents_by_id[identifier], number)
        for number, identifier in enumerate(citation_order, start=1)
        if identifier in documents_by_id
    ]
    abstained = bool(response.get("abstained", False))
    grounded = (
        bool(response["grounded"])
        if "grounded" in response
        else bool(citations) and not abstained
    )
    elapsed_ms = int((time.monotonic() - started_at) * 1000)
    chat_log = ChatLog(
        conversation_id=conversation_id,
        user_id=current_user.id,
        language=resolved_language,
        message=request.message,
        answer=answer,
        sources_json=json.dumps([citation.model_dump() for citation in citations]),
        grounded=grounded,
        abstained=abstained,
        retrieved_count=len(retrieved_documents),
        response_ms=elapsed_ms,
    )
    session.add(chat_log)
    try:
        await session.commit()
        await session.refresh(chat_log)
    except SQLAlchemyError as exc:
        await session.rollback()
        logger.exception("Could not save chat log for user %s", current_user.id)
        raise HTTPException(
            status_code=500,
            detail="The answer was generated but could not be saved to conversation history.",
        ) from exc

    logger.info(
        "Chat completed: input_language=%s response_language=%s retrieved=%d cited=%d abstained=%s",
        response.get("input_language", "unknown"),
        request.language,
        len(retrieved_documents),
        len(citations),
        abstained,
    )
    verified_claim_items = [
        VerifiedClaimExplanation(
            text=str(item["text"]),
            quote=str(item["quote"]),
            citation_number=int(item["citation_number"]),
        )
        for item in response.get("verified_claims", [])
        if isinstance(item, dict)
    ]
    if local_answer is not None:
        explain_note = "Answered directly as a conversational greeting/capability query without document retrieval."
        retrieval_mode = "conversational"
    elif abstained:
        explain_note = "Abstained safely because retrieved university documents did not contain verifiable verbatim evidence for the question."
        retrieval_mode = "hybrid+rerank"
    elif grounded:
        explain_note = "Every claim was verified against a verbatim quote from the cited Eastern University document(s)."
        retrieval_mode = "hybrid+rerank"
    else:
        explain_note = "Best-effort or fallback excerpt returned; verify details with official Eastern University sources."
        retrieval_mode = "hybrid+rerank"

    explanation = AnswerExplanation(
        detected_language=str(response.get("input_language", resolved_language)),
        query_intent=str(response.get("intent") or classify_query_intent(request.message)),
        retrieval_mode=retrieval_mode,
        retrieved_chunks=len(retrieved_documents),
        cited_sources=len(citations),
        draft_claims=int(response.get("draft_claim_count", 0)),
        verified_claims_count=int(
            response.get("supported_claim_count", len(verified_claim_items))
        ),
        verified_claims=verified_claim_items,
        note=explain_note,
    )
    return ChatResponse(
        message_id=chat_log.id,
        answer=answer,
        sources=citations,
        confidence=None,
        grounded=grounded,
        abstained=abstained,
        conversation_id=conversation_id,
        explanation=explanation,
    )


@app.get("/api/v1/conversations", response_model=ConversationListResponse)
async def list_conversations(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ConversationListResponse:
    rows = (
        await session.scalars(
            select(ChatLog)
            .where(ChatLog.user_id == current_user.id)
            .order_by(ChatLog.created_at.asc())
        )
    ).all()
    grouped: dict[UUID, dict] = {}
    for row in rows:
        entry = grouped.get(row.conversation_id)
        if entry is None:
            grouped[row.conversation_id] = {
                "conversation_id": row.conversation_id,
                "title": " ".join(row.message.split())[:80] or "Conversation",
                "language": row.language,
                "message_count": 1,
                "last_message_at": row.created_at,
            }
        else:
            entry["message_count"] += 1
            entry["language"] = row.language
            if row.created_at >= entry["last_message_at"]:
                entry["last_message_at"] = row.created_at

    summaries = sorted(
        (ConversationSummary(**item) for item in grouped.values()),
        key=lambda item: item.last_message_at,
        reverse=True,
    )
    return ConversationListResponse(conversations=summaries[:30])


@app.get(
    "/api/v1/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
)
async def get_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ConversationDetailResponse:
    rows = (
        await session.scalars(
            select(ChatLog)
            .where(
                ChatLog.conversation_id == conversation_id,
                ChatLog.user_id == current_user.id,
            )
            .order_by(ChatLog.created_at.asc())
        )
    ).all()
    if not rows:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    messages = [
        ConversationMessage(
            id=row.id,
            language=row.language,
            message=row.message,
            answer=row.answer,
            sources=_parse_stored_sources(row.sources_json),
            grounded=bool(row.grounded) if row.grounded is not None else False,
            feedback=row.feedback if row.feedback in ("up", "down") else None,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return ConversationDetailResponse(
        conversation_id=conversation_id,
        messages=messages,
    )


@app.delete(
    "/api/v1/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    result = await session.execute(
        delete(ChatLog).where(
            ChatLog.conversation_id == conversation_id,
            ChatLog.user_id == current_user.id,
        )
    )
    if not result.rowcount:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    await session.commit()


@app.post(
    "/api/v1/chat/{message_id}/feedback",
    response_model=FeedbackResponse,
)
async def submit_feedback(
    message_id: UUID,
    payload: FeedbackRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> FeedbackResponse:
    chat_log = await session.scalar(
        select(ChatLog).where(
            ChatLog.id == message_id,
            ChatLog.user_id == current_user.id,
        )
    )
    if chat_log is None:
        raise HTTPException(status_code=404, detail="Message not found.")
    chat_log.feedback = payload.feedback
    await session.commit()
    return FeedbackResponse(id=chat_log.id, feedback=payload.feedback)
