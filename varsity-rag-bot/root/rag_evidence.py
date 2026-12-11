import re
from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.documents import Document
from pydantic import BaseModel, Field

if __package__:
    from .rag_retrieval import evidence_id
else:
    from rag_retrieval import evidence_id


class DraftClaim(BaseModel):
    text: str = Field(min_length=1)
    evidence_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class DraftAnswer(BaseModel):
    claims: list[DraftClaim]


class ClaimReview(BaseModel):
    supported_claim_indices: list[int]


@dataclass(frozen=True)
class SupportedClaim:
    text: str
    evidence_id: str
    quote: str


def claims_with_verifiable_quotes(
    claims: Sequence[DraftClaim],
    documents: Sequence[Document],
) -> list[SupportedClaim]:
    evidence_by_id = {
        evidence_id(document): _normalize_quote(document.page_content)
        for document in documents
    }
    valid_claims: list[SupportedClaim] = []
    for claim in claims:
        evidence = evidence_by_id.get(claim.evidence_id)
        quote = _normalize_quote(claim.quote)
        if evidence and quote and quote in evidence:
            valid_claims.append(
                SupportedClaim(
                    text=claim.text.strip(),
                    evidence_id=claim.evidence_id,
                    quote=claim.quote.strip(),
                )
            )
    return valid_claims


def reviewed_claims(
    claims: Sequence[SupportedClaim],
    review: ClaimReview,
) -> list[SupportedClaim]:
    supported_indices = {
        index
        for index in review.supported_claim_indices
        if 0 <= index < len(claims)
    }
    return [
        claim for index, claim in enumerate(claims) if index in supported_indices
    ]


def format_cited_answer(
    claims: Sequence[SupportedClaim],
    citation_numbers: dict[str, int],
) -> str:
    return "\n\n".join(
        f"{claim.text} [{citation_numbers[claim.evidence_id]}]"
        for claim in claims
    )


def abstention_message(language: str) -> str:
    if language in {"bn", "বাংলা"}:
        return "দুঃখিত, উপলভ্য বিশ্ববিদ্যালয় নথিতে এই প্রশ্নের নির্ভরযোগ্য উত্তর পাওয়া যায়নি।"
    return "I couldn't verify an answer from the available university documents."


def _normalize_quote(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()
