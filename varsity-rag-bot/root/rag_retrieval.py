import math
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Sequence
from hashlib import sha256
from typing import Any, Literal, Protocol, TypedDict

from langchain_core.documents import Document

RetrievalMode = Literal["dense", "hybrid", "hybrid_rerank", "final"]
Reranker = Callable[[str, Sequence[Document]], Sequence[float]]


class VectorStoreDocuments(TypedDict):
    ids: list[str]
    documents: list[str | None]
    metadatas: list[dict[str, Any] | None]


class VectorStore(Protocol):
    def get(self, *, include: list[str]) -> VectorStoreDocuments: ...

    def similarity_search(
        self,
        query: str,
        *,
        k: int,
        filter: dict[str, Any] | None = None,
    ) -> list[Document]: ...


_TOKEN_PATTERN = re.compile(r"\w+", re.UNICODE)
_WORD_PATTERN = re.compile(r"[\w\u0980-\u09ff]+", re.UNICODE)
_BANGLA_RANGE = ("\u0980", "\u09ff")
_BM25_STOPWORDS = {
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
    "give",
    "has",
    "have",
    "how",
    "i",
    "in",
    "is",
    "it",
    "me",
    "my",
    "of",
    "offer",
    "offered",
    "offers",
    "on",
    "or",
    "please",
    "provide",
    "provides",
    "show",
    "tell",
    "that",
    "the",
    "there",
    "this",
    "to",
    "what",
    "when",
    "where",
    "which",
    "who",
    "with",
    "you",
    "your",
}
_UNIVERSITY_BOILERPLATE_TOKENS = {
    "eastern",
    "university",
    "eu",
    "easternuni",
    "ইস্টার্ন",
    "ইউনিভার্সিটি",
    "ইউনিভার্সিটিতে",
    "ইউনিভার্সিটির",
}
_UNIVERSITY_BOILERPLATE_RE = re.compile(
    r"\b(?:eastern\s+university|easternuni)\b",
    flags=re.IGNORECASE,
)
_BANGLISH_TERMS = {
    "ache",
    "chara",
    "kemon",
    "khoroch",
    "kobe",
    "kothay",
    "koto",
    "koyta",
    "lagbe",
    "lage",
    "naki",
    "nite",
    "theke",
    "te",
    "vorti",
}
_LOCATION_QUERY_TERMS = {
    "address",
    "campus",
    "kothay",
    "located",
    "location",
    "where",
    "অবস্থান",
    "কোথায়",
    "কোথায়",
    "ঠিকানা",
}
_LOCATION_QUERY_EXPANSION = (
    "address location campus Road 6 Block B Ashulia Model Town Dhaka 1345"
)
_BANGLISH_TO_BANGLA = {
    "ache": "আছে",
    "bochore": "বছরে",
    "chara": "ছাড়া",
    "hobe": "হবে",
    "kemon": "কেমন",
    "khoroch": "খরচ",
    "kobe": "কবে",
    "kon": "কোন",
    "kothay": "কোথায়",
    "kokhon": "কখন",
    "koto": "কত",
    "koyta": "কয়টা",
    "ki": "কি",
    "lagbe": "লাগবে",
    "lage": "লাগে",
    "mash": "মাস",
    "nite": "নিতে",
    "theke": "থেকে",
    "te": "তে",
    "vorti": "ভর্তি",
}
_BANGLA_TO_ENGLISH = {
    "স্নাতক": "undergraduate",
    "স্নাতকে": "undergraduate",
    "ভর্তি": "admission",
    "ভর্তির": "admission",
    "জন্য": "for",
    "কত": "how many",
    "বছরের": "years",
    "বছরে": "per year",
    "পড়াশোনা": "schooling",
    "প্রয়োজন": "required",
    "এসএসসি": "SSC",
    "এইচএসসি": "HSC",
    "ন্যূনতম": "minimum",
    "জিপিএ": "GPA",
    "একটি": "one",
    "পরীক্ষায়": "exam",
    "মোট": "combined",
    "লাগবে": "required",
    "কোন": "which",
    "বিষয়গুলো": "subjects",
    "বিষয়": "subjects",
    "ও": "and",
    "লেভেলে": "level",
    "লেভেল": "level",
    "কয়টি": "how many",
    "ডিপ্লোমা": "diploma",
    "সম্পন্ন": "completed",
    "শিক্ষার্থীর": "student",
    "ফার্মেসি": "pharmacy",
    "আইন": "law",
    "বাদে": "except",
    "সেমিস্টার": "semester",
    "সাধারণ": "regular",
    "মেয়াদ": "duration",
    "মাস": "months",
    "স্প্রিং": "spring",
    "মাসগুলোতে": "months",
    "সামার": "summer",
    "কখন": "when",
    "ফল": "fall",
    "ইন্টেক": "intake",
    "প্রতিটির": "each",
    "বিশ্ববিদ্যালয়ে": "university",
    "প্রোগ্রাম": "program",
    "গণিত": "mathematics",
    "মাস্টার্সে": "masters",
    "আবেদনের": "application",
    "ব্যাচেলর": "bachelor",
    "পর্যায়ে": "level",
    "অভিজ্ঞতা": "experience",
    "ডিগ্রি": "degree",
    "সরাসরি": "direct",
    "পরীক্ষা": "exam",
    "ছাড়া": "without",
    "অফলাইনে": "offline",
    "আবেদন": "application",
    "ফরমের": "form",
    "দাম": "price",
    "ক্লাস": "classes",
    "শুরুর": "start",
    "সম্ভাব্য": "tentative",
    "তারিখ": "date",
    "শিক্ষার্থীদের": "students",
    "আবাসনের": "accommodation",
    "ব্যবস্থা": "facilities",
    "আছে": "available",
    "কি": "is",
    "ক্যাম্পাসে": "campus",
    "যাতায়াতের": "transport",
    "এবং": "and",
    "কারা": "who",
    "ব্যবহার": "use",
    "করতে": "use",
    "পারেন": "can",
    "বাস": "bus",
    "রুটগুলো": "routes",
    "রুট": "route",
    "যায়": "serve",
    "যোগ্যতা": "eligibility requirements",
    "টিউশন": "tuition",
    "ফি": "fees",
    "খরচ": "tuition cost fees",
    "ওয়েভার": "waiver",
    "বৃত্তি": "scholarship",
    "স্কলারশিপ": "scholarship",
    "ক্রেডিট": "credit",
    "কারিকুলাম": "curriculum",
    "কোর্স": "courses",
    "পূর্বশর্ত": "prerequisite",
    "সিএসই": "CSE",
    "বিভাগে": "department",
    "বিভাগ": "department",
    "হতে": "for",
    "নিতে": "for",
    "লাগে": "required",
    "প্রোগ্রামগুলো": "programs",
    "স্নাতকোত্তর": "graduate",
    "হোস্টেল": "hostel",
    "নোটিশ": "notice",
    "শিক্ষক": "faculty",
    "কর্মকর্তা": "officials",
    "কাগজপত্র": "required documents",
    "কাগজ": "documents",
}


def detect_query_language(query: str) -> Literal["en", "bn", "banglish"]:
    if any(_BANGLA_RANGE[0] <= character <= _BANGLA_RANGE[1] for character in query):
        return "bn"
    words = {word.casefold() for word in _WORD_PATTERN.findall(query)}
    if words.intersection(_BANGLISH_TERMS):
        return "banglish"
    return "en"


def normalize_query(query: str) -> str:
    normalized = unicodedata.normalize("NFKC", query)

    def replace_word(match: re.Match[str]) -> str:
        word = match.group(0)
        return _BANGLISH_TO_BANGLA.get(word.casefold(), word)

    normalized = _TOKEN_PATTERN.sub(replace_word, normalized)
    return " ".join(normalized.split())


def query_variants(query: str) -> list[str]:
    original = " ".join(unicodedata.normalize("NFKC", query).split())
    normalized = normalize_query(original)
    variants = [original]
    if normalized != original:
        variants.append(normalized)
    if detect_query_language(original) == "bn":
        translated = _translate_bengali_terms(original)
        if translated and translated not in variants:
            variants.append(translated)
    return variants


def expand_query_for_location(query: str) -> str:
    tokens = set(
        _WORD_PATTERN.findall(unicodedata.normalize("NFKC", query).casefold())
    )
    if tokens.isdisjoint(_LOCATION_QUERY_TERMS):
        return query
    return f"{query} {_LOCATION_QUERY_EXPANSION}"


def _translate_bengali_terms(query: str) -> str:
    translated_words = []
    for word in _WORD_PATTERN.findall(unicodedata.normalize("NFKC", query)):
        if word.casefold() in _BANGLA_TO_ENGLISH:
            translated_words.extend(_BANGLA_TO_ENGLISH[word.casefold()].split())
        elif word.isascii():
            translated_words.append(word)
    return " ".join(translated_words)


def evidence_id(document: Document) -> str:
    value = document.metadata.get("chunk_id")
    if isinstance(value, str) and value:
        return value

    source = str(document.metadata.get("source", ""))
    page = str(document.metadata.get("page", ""))
    section = str(document.metadata.get("section", ""))
    fingerprint = f"{source}\0{page}\0{section}\0{document.page_content}"
    return sha256(fingerprint.encode("utf-8")).hexdigest()


def documents_from_vectorstore(vectorstore: VectorStore) -> list[Document]:
    result = vectorstore.get(include=["documents", "metadatas"])
    documents: list[Document] = []
    for document_id, content, metadata in zip(
        result["ids"],
        result["documents"],
        result["metadatas"],
        strict=True,
    ):
        if content is None:
            continue
        document_metadata = dict(metadata or {})
        document_metadata.setdefault("chunk_id", document_id)
        documents.append(
            Document(page_content=content, metadata=document_metadata)
        )
    return documents


class HybridRetriever:
    def __init__(
        self,
        vectorstore: VectorStore | None,
        corpus: Sequence[Document],
        vector_filter: dict[str, Any] | None = None,
    ) -> None:
        self._vectorstore = vectorstore
        self._corpus = list(corpus)
        self._vector_filter = vector_filter
        self._tokenized_documents = [
            _tokenize(_document_bm25_text(document)) for document in self._corpus
        ]
        self._document_frequencies: Counter[str] = Counter()
        for tokens in self._tokenized_documents:
            self._document_frequencies.update(set(tokens))
        self._average_document_length = (
            sum(map(len, self._tokenized_documents)) / len(self._tokenized_documents)
            if self._tokenized_documents
            else 0.0
        )

    def retrieve(
        self,
        query: str,
        *,
        mode: RetrievalMode = "final",
        top_k: int = 4,
        candidate_k: int = 20,
        reranker: Reranker | None = None,
    ) -> list[Document]:
        if not self._corpus:
            return []

        if mode == "dense":
            return self._dense_rank(query, top_k)

        if mode == "hybrid_rerank" and reranker is None:
            raise ValueError("hybrid_rerank mode requires a reranker.")

        variants = query_variants(query) if mode == "final" else [query]
        if mode == "final" and _UNIVERSITY_BOILERPLATE_RE.search(query):
            focused = " ".join(_UNIVERSITY_BOILERPLATE_RE.sub(" ", query).split())
            if len(_tokenize_query(focused)) >= 1 and focused not in variants:
                variants.append(focused)
        rankings: list[list[Document]] = []
        for variant in variants:
            if self._vectorstore is not None:
                rankings.append(self._dense_rank(variant, candidate_k))
            rankings.append(self._bm25_rank(variant, candidate_k))

        candidates = reciprocal_rank_fusion(rankings, limit=candidate_k)
        if mode == "hybrid_rerank":
            assert reranker is not None
            scores = list(reranker(query, candidates))
            if len(scores) != len(candidates):
                raise ValueError("Reranker must return one score per candidate.")
            candidates = [
                document
                for _, document in sorted(
                    zip(scores, candidates, strict=True),
                    key=lambda item: (-item[0], evidence_id(item[1])),
                )
            ]
        elif mode == "final" and len(candidates) > 1:
            candidates = _rerank_candidates(query, candidates)
        return _diversify_by_source(candidates, top_k=top_k, max_per_source=2)

    def _dense_rank(self, query: str, limit: int) -> list[Document]:
        if self._vectorstore is None:
            return []
        if self._vector_filter is None:
            return self._vectorstore.similarity_search(query, k=limit)
        return self._vectorstore.similarity_search(
            query,
            k=limit,
            filter=self._vector_filter,
        )

    def _bm25_rank(self, query: str, limit: int) -> list[Document]:
        query_tokens = _tokenize_query(query)
        if not query_tokens or not self._corpus or not self._average_document_length:
            return []

        query_counts = Counter(query_tokens)
        document_count = len(self._corpus)
        k1 = 1.5
        b = 0.75
        scored: list[tuple[float, str, Document]] = []
        for document, tokens in zip(
            self._corpus, self._tokenized_documents, strict=True
        ):
            frequencies = Counter(tokens)
            score = 0.0
            for term, query_frequency in query_counts.items():
                term_frequency = frequencies.get(term, 0)
                if not term_frequency:
                    continue
                document_frequency = self._document_frequencies[term]
                inverse_frequency = math.log(
                    1
                    + (document_count - document_frequency + 0.5)
                    / (document_frequency + 0.5)
                )
                denominator = term_frequency + k1 * (
                    1 - b + b * len(tokens) / self._average_document_length
                )
                score += (
                    inverse_frequency
                    * term_frequency
                    * (k1 + 1)
                    / denominator
                    * query_frequency
                )
            if score > 0:
                scored.append((score, evidence_id(document), document))

        scored.sort(key=lambda item: (-item[0], item[1]))
        return [document for _, _, document in scored[:limit]]


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[Document]],
    *,
    limit: int,
    rank_constant: int = 60,
) -> list[Document]:
    scores: dict[str, float] = {}
    documents: dict[str, Document] = {}
    for ranking in rankings:
        for rank, document in enumerate(ranking, start=1):
            identifier = evidence_id(document)
            scores[identifier] = scores.get(identifier, 0.0) + (
                1.0 / (rank_constant + rank)
            )
            documents.setdefault(identifier, document)

    ordered_ids = sorted(scores, key=lambda identifier: (-scores[identifier], identifier))
    return [documents[identifier] for identifier in ordered_ids[:limit]]


_INTENT_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tuition", ("tuition", "fee", "fees", "cost", "bdt", "credit rate", "package", "টিউশন", "ফি", "খরচ", "khoroch")),
    ("scholarship", ("waiver", "scholarship", "financial aid", "ওয়েভার", "বৃত্তি", "স্কলারশিপ")),
    ("admission", ("admission", "eligib", "apply", "ssc", "hsc", "diploma", "o-level", "a-level", "ভর্তি", "আবেদন", "যোগ্যতা", "vorti")),
    ("curriculum", ("curriculum", "syllabus", "prerequisite", "course list", "কারিকুলাম", "পূর্বশর্ত")),
    ("notice", ("notice", "announcement", "circular", "নোটিশ")),
    ("campus", ("hostel", "transport", "bus", "club", "medical", "career", "campus", "location", "address", "হোস্টেল", "বাস", "ক্যাম্পাস", "ঠিকানা")),
    ("academic", ("cgpa", "gpa", "probation", "attendance", "exam", "semester", "registration", "standing", "credit transfer", "পরীক্ষা", "সেমিস্টার")),
    ("program", ("program", "programs", "degree", "degrees", "bba", "mba", "emba", "cse", "eee", "civil", "pharmacy", "ll.b", "ll.m", "english", "প্রোগ্রাম", "ডিগ্রি")),
    ("contact", ("contact", "phone", "email", "office", "official", "faculty", "head", "dean", "শিক্ষক", "কর্মকর্তা")),
)


def classify_query_intent(query: str) -> str:
    lowered = unicodedata.normalize("NFKC", query).casefold()
    for intent, keywords in _INTENT_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return intent
    return "general"


def _rerank_candidates(
    query: str, candidates: Sequence[Document]
) -> list[Document]:
    query_terms = set(_tokenize_query(query))
    if not query_terms:
        return list(candidates)
    intent = classify_query_intent(query)
    course_codes = {
        match.group(0).casefold()
        for match in re.finditer(r"\b[a-z]{2,4}\s*-?\s*\d{3,4}\b", query, re.IGNORECASE)
    }
    total = len(candidates)
    scored: list[tuple[float, int, Document]] = []
    for rank, document in enumerate(candidates):
        rrf_prior = (total - rank) / total
        metadata = document.metadata or {}
        title_tokens = set(
            _tokenize(
                f"{metadata.get('document_title', '')} {metadata.get('section', '')}"
            )
        )
        body_tokens = set(_tokenize(document.page_content))
        title_overlap = len(query_terms & title_tokens) / len(query_terms)
        body_overlap = len(query_terms & body_tokens) / len(query_terms)
        code_bonus = 0.0
        if course_codes:
            lowered = document.page_content.casefold()
            if any(code in lowered for code in course_codes):
                code_bonus = 0.35
        intent_bonus = 0.0
        doc_type = str(metadata.get("document_type", "")).casefold()
        if intent != "general" and doc_type == intent:
            intent_bonus = 0.12
        status_penalty = 0.0
        if str(metadata.get("status", "")).casefold() in {"archived", "expired"}:
            status_penalty = -0.35
        score = (
            0.55 * rrf_prior
            + 0.25 * title_overlap
            + 0.20 * body_overlap
            + code_bonus
            + intent_bonus
            + status_penalty
        )
        scored.append((score, rank, document))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [document for _, _, document in scored]


def _document_bm25_text(document: Document) -> str:
    metadata = document.metadata or {}
    title = str(metadata.get("document_title") or "").strip()
    section = str(metadata.get("section") or "").strip()
    doc_type = str(metadata.get("document_type") or "").strip()
    parts = [part for part in (title, title, section, doc_type, document.page_content) if part]
    return "\n".join(parts)


def _diversify_by_source(
    candidates: Sequence[Document], *, top_k: int, max_per_source: int = 2
) -> list[Document]:
    if len(candidates) <= top_k:
        return list(candidates)
    selected: list[Document] = []
    overflow: list[Document] = []
    source_counts: Counter[str] = Counter()
    for document in candidates:
        source = str(document.metadata.get("source") or "")
        if source and source_counts[source] >= max_per_source:
            overflow.append(document)
            continue
        selected.append(document)
        if source:
            source_counts[source] += 1
        if len(selected) >= top_k:
            return selected
    for document in overflow:
        selected.append(document)
        if len(selected) >= top_k:
            break
    return selected


def _stem_token(token: str) -> str:
    if not token.isascii() or len(token) <= 3:
        return token
    if token.endswith("ies") and len(token) > 4:
        return f"{token[:-3]}y"
    if token.endswith("s") and not token.endswith("ss") and len(token) > 3:
        return token[:-1]
    return token


def _tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return [_stem_token(token) for token in _WORD_PATTERN.findall(normalized)]


def _tokenize_query(query: str) -> list[str]:
    raw_tokens = _tokenize(query)
    filtered = [token for token in raw_tokens if token not in _BM25_STOPWORDS]
    specific = [
        token for token in filtered if token not in _UNIVERSITY_BOILERPLATE_TOKENS
    ]
    if specific:
        return specific
    if filtered:
        return filtered
    return raw_tokens
