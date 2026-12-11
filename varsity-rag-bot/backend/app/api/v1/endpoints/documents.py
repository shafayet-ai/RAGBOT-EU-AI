import asyncio
import json
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ....core.database import get_db
from ....core.security import get_current_user
from ....models import User, UserDocument
from ....services.user_docs import (
    ALLOWED_USER_DOC_EXTENSIONS,
    MAX_USER_DOC_BYTES,
    answer_from_user_chunks,
    extract_document_chunks,
    rank_user_chunks,
)

router = APIRouter(prefix="/documents", tags=["user-documents"])


class AskDocumentRequest(BaseModel):
    document_id: UUID
    question: str = Field(min_length=1, max_length=2000)
    language: Literal["en", "bn"] = "en"


@router.get("")
async def list_user_documents(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    docs = (
        await session.scalars(
            select(UserDocument)
            .where(UserDocument.user_id == current_user.id)
            .order_by(UserDocument.created_at.desc())
        )
    ).all()
    return {
        "documents": [
            {
                "id": str(doc.id),
                "filename": doc.filename,
                "file_type": doc.file_type,
                "size_bytes": doc.size_bytes,
                "page_count": doc.page_count,
                "created_at": doc.created_at.isoformat(),
            }
            for doc in docs
        ]
    }


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_user_document(
    file: Annotated[UploadFile, File()],
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    filename = Path(file.filename or "").name.strip()
    suffix = Path(filename).suffix.lower()
    if not filename or suffix not in ALLOWED_USER_DOC_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Only PDF, DOCX, Markdown, and plain-text files are supported.",
        )
    content = await file.read(MAX_USER_DOC_BYTES + 1)
    if len(content) > MAX_USER_DOC_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Uploaded academic documents are limited to 10 MiB.",
        )
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")

    try:
        page_count, chunks = await asyncio.to_thread(
            extract_document_chunks, filename, content
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not chunks:
        raise HTTPException(
            status_code=422,
            detail="No readable text could be extracted from this document.",
        )

    doc = UserDocument(
        user_id=current_user.id,
        filename=filename,
        file_type=suffix.lstrip("."),
        size_bytes=len(content),
        page_count=page_count,
        chunks_json=json.dumps(chunks),
    )
    session.add(doc)
    await session.commit()
    await session.refresh(doc)
    return {
        "id": str(doc.id),
        "filename": doc.filename,
        "file_type": doc.file_type,
        "size_bytes": doc.size_bytes,
        "page_count": doc.page_count,
        "chunk_count": len(chunks),
        "created_at": doc.created_at.isoformat(),
    }


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    result = await session.execute(
        delete(UserDocument).where(
            UserDocument.id == document_id,
            UserDocument.user_id == current_user.id,
        )
    )
    if not result.rowcount:
        raise HTTPException(status_code=404, detail="Document not found.")
    await session.commit()


@router.post("/ask")
async def ask_user_document(
    payload: AskDocumentRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    doc = await session.scalar(
        select(UserDocument).where(
            UserDocument.id == payload.document_id,
            UserDocument.user_id == current_user.id,
        )
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    chunks = json.loads(doc.chunks_json)
    selected = rank_user_chunks(payload.question, chunks, top_k=5)
    answer = await asyncio.to_thread(
        answer_from_user_chunks,
        payload.question,
        doc.filename,
        selected,
        payload.language,
    )
    return {
        "document_id": str(doc.id),
        "filename": doc.filename,
        "answer": answer,
        "citations": [
            {
                "page": c["page"],
                "snippet": c["content"][:300],
            }
            for c in selected
        ],
    }
