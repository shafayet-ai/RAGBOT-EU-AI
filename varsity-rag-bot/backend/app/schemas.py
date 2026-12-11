from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .models import UserRole


class RegisterRequest(BaseModel):
    student_id: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9][A-Za-z0-9-]*$")
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=12, max_length=72)

    model_config = ConfigDict(extra="forbid")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("student_id")
    @classmethod
    def normalize_student_id(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("full_name")
    @classmethod
    def strip_full_name(cls, value: str) -> str:
        full_name = value.strip()
        if not full_name:
            raise ValueError("Full name cannot be blank.")
        return full_name

    @field_validator("password")
    @classmethod
    def enforce_bcrypt_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes.")
        return value


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_id: str | None = None
    email: EmailStr
    full_name: str
    role: UserRole
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    language: Literal["auto", "en", "bn"] = "en"

    @field_validator("message", mode="before")
    @classmethod
    def strip_message(cls, value: str) -> str:
        return value.strip()


class Citation(BaseModel):
    evidence_id: str = ""
    citation_number: int = 0
    title: str
    url: str | None = None
    page: int | None = None
    section: str | None = None
    published_at: str | None = None
    status: str | None = None
    snippet: str


class VerifiedClaimExplanation(BaseModel):
    text: str
    quote: str
    citation_number: int


class AnswerExplanation(BaseModel):
    detected_language: str
    query_intent: str
    retrieval_mode: str
    retrieved_chunks: int
    cited_sources: int
    draft_claims: int = 0
    verified_claims_count: int = 0
    verified_claims: list[VerifiedClaimExplanation] = Field(default_factory=list)
    note: str


class ChatResponse(BaseModel):
    message_id: UUID | None = None
    answer: str
    sources: list[Citation]
    confidence: float | None = None
    grounded: bool
    abstained: bool = False
    conversation_id: UUID
    explanation: AnswerExplanation | None = None


class ConversationSummary(BaseModel):
    conversation_id: UUID
    title: str
    language: str
    message_count: int
    last_message_at: datetime


class ConversationListResponse(BaseModel):
    conversations: list[ConversationSummary]


class ConversationMessage(BaseModel):
    id: UUID
    language: str
    message: str
    answer: str
    sources: list[Citation] = Field(default_factory=list)
    grounded: bool = False
    feedback: Literal["up", "down"] | None = None
    created_at: datetime


class ConversationDetailResponse(BaseModel):
    conversation_id: UUID
    messages: list[ConversationMessage]


class FeedbackRequest(BaseModel):
    feedback: Literal["up", "down"] | None


class FeedbackResponse(BaseModel):
    id: UUID
    feedback: Literal["up", "down"] | None


class AdminUsersResponse(BaseModel):
    users: list[UserResponse]
    total: int


class AdminOverview(BaseModel):
    application: str
    application_version: str
    python_version: str
    rag_provider: str
    chat_model: str
    embedding_model: str
    vector_store: str
    database_engine: str
    database_status: Literal["connected"]
    user_count: int
    chat_count: int
    source_document_count: int
    indexed_chunk_count: int
    helpful_feedback_count: int = 0
    unhelpful_feedback_count: int = 0


class AdminChatLogItem(BaseModel):
    id: UUID
    conversation_id: UUID
    user_email: str
    user_full_name: str
    student_id: str | None = None
    language: str
    message: str
    answer: str
    grounded: bool | None = None
    feedback: Literal["up", "down"] | None = None
    created_at: datetime


class AdminChatLogsResponse(BaseModel):
    logs: list[AdminChatLogItem]
    total: int
    helpful_count: int
    unhelpful_count: int


class AdminDocument(BaseModel):
    filename: str
    size_bytes: int
    modified_at: datetime
    managed: bool
    published_date: str | None = None
    effective_date: str | None = None
    expiration_date: str | None = None
    version: str | None = None
    status: Literal["current", "archived", "draft"] = "current"
    notes: str | None = None


class DocumentMetadataUpdate(BaseModel):
    filename: str = Field(min_length=1, max_length=512)
    published_date: str | None = Field(default=None, max_length=32)
    effective_date: str | None = Field(default=None, max_length=32)
    expiration_date: str | None = Field(default=None, max_length=32)
    version: str | None = Field(default=None, max_length=64)
    status: Literal["current", "archived", "draft"] = "current"
    notes: str | None = Field(default=None, max_length=1000)


class AdminDocumentsResponse(BaseModel):
    documents: list[AdminDocument]
    total: int


class ReindexResponse(BaseModel):
    indexed_chunk_count: int
    source_document_count: int
    message: str


class ScrapeResponse(BaseModel):
    succeeded: int
    skipped: int
    failed: int
    indexed_chunk_count: int
    source_document_count: int
    message: str
