import unittest

from langchain_core.documents import Document

from root.rag_retrieval import (
    HybridRetriever,
    detect_query_language,
    expand_query_for_location,
    normalize_query,
    query_variants,
)


class FakeVectorStore:
    def __init__(self, ranked_documents: list[Document]) -> None:
        self.ranked_documents = ranked_documents
        self.queries: list[str] = []
        self.filters: list[dict | None] = []

    def similarity_search(
        self, query: str, *, k: int, filter: dict | None = None
    ) -> list[Document]:
        self.queries.append(query)
        self.filters.append(filter)
        return self.ranked_documents[:k]


class QueryNormalizationTests(unittest.TestCase):
    def test_detects_english_bangla_and_banglish(self) -> None:
        self.assertEqual(detect_query_language("Which courses are required?"), "en")
        self.assertEqual(detect_query_language("কোন কোর্স লাগবে?"), "bn")
        self.assertEqual(detect_query_language("CSE te ki course ache?"), "banglish")

    def test_normalizes_banglish_without_discarding_original_query(self) -> None:
        query = "CSE te ki ki course ache?"

        self.assertEqual(normalize_query(query), "CSE তে কি কি course আছে?")
        self.assertEqual(
            query_variants(query),
            [query, "CSE তে কি কি course আছে?"],
        )

    def test_adds_english_lexical_variant_for_bangla_queries(self) -> None:
        query = "স্নাতকে ভর্তির জন্য কত বছরের পড়াশোনা প্রয়োজন?"

        self.assertEqual(
            query_variants(query),
            [
                query,
                "undergraduate admission for how many years schooling required",
            ],
        )

    def test_translates_bangla_campus_service_terms_for_retrieval(self) -> None:
        hostel_query = "বিশ্ববিদ্যালয়ে শিক্ষার্থীদের আবাসনের ব্যবস্থা আছে কি?"
        transport_query = (
            "ক্যাম্পাসে যাতায়াতের ব্যবস্থা আছে কি, এবং কারা ব্যবহার করতে পারেন?"
        )

        self.assertIn(
            "university students accommodation facilities available is",
            query_variants(hostel_query),
        )
        self.assertIn(
            "campus transport facilities available is and who use use can",
            query_variants(transport_query),
        )

    def test_expands_location_queries_without_changing_other_queries(self) -> None:
        location_query = "Where is Eastern University?"
        regular_query = "What are CSE admission requirements?"

        self.assertIn("Ashulia", expand_query_for_location(location_query))
        self.assertIn(
            "Dhaka", expand_query_for_location("Eastern University কোথায়?")
        )
        self.assertEqual(expand_query_for_location(regular_query), regular_query)


class HybridRetrieverTests(unittest.TestCase):
    def test_hybrid_fusion_can_promote_a_lexical_match(self) -> None:
        irrelevant = Document(
            page_content="Scholarship information and awards",
            metadata={"chunk_id": "irrelevant"},
        )
        relevant = Document(
            page_content="CSE admission requires physics and mathematics",
            metadata={"chunk_id": "relevant"},
        )
        vectorstore = FakeVectorStore([irrelevant, relevant])
        retriever = HybridRetriever(vectorstore, [irrelevant, relevant])

        result = retriever.retrieve(
            "CSE admission physics mathematics",
            mode="hybrid",
            top_k=2,
            candidate_k=2,
        )

        self.assertEqual([document.metadata["chunk_id"] for document in result], [
            "relevant",
            "irrelevant",
        ])

    def test_final_mode_searches_original_and_normalized_variants(self) -> None:
        document = Document(
            page_content="CSE admission information",
            metadata={"chunk_id": "cse"},
        )
        vectorstore = FakeVectorStore([document])
        retriever = HybridRetriever(vectorstore, [document])

        retriever.retrieve(
            "CSE te ki admission lagbe?",
            mode="final",
            top_k=1,
            candidate_k=1,
        )

        self.assertEqual(
            vectorstore.queries,
            ["CSE te ki admission lagbe?", "CSE তে কি admission লাগবে?"],
        )

    def test_source_filter_is_applied_to_dense_search(self) -> None:
        document = Document(
            page_content="CSE admission information",
            metadata={"chunk_id": "cse"},
        )
        vectorstore = FakeVectorStore([document])
        retriever = HybridRetriever(
            vectorstore,
            [document],
            vector_filter={"source": {"$in": ["active.md"]}},
        )

        retriever.retrieve("admission", mode="dense", top_k=1)

        self.assertEqual(
            vectorstore.filters,
            [{"source": {"$in": ["active.md"]}}],
        )

    def test_hybrid_rerank_requires_and_uses_a_scorer(self) -> None:
        first = Document(page_content="one", metadata={"chunk_id": "one"})
        second = Document(page_content="two", metadata={"chunk_id": "two"})
        vectorstore = FakeVectorStore([first, second])
        retriever = HybridRetriever(vectorstore, [first, second])

        with self.assertRaisesRegex(ValueError, "requires a reranker"):
            retriever.retrieve("query", mode="hybrid_rerank")

        result = retriever.retrieve(
            "query",
            mode="hybrid_rerank",
            top_k=2,
            candidate_k=2,
            reranker=lambda _query, documents: [
                1.0 if document.page_content == "two" else 0.0
                for document in documents
            ],
        )
        self.assertEqual(result[0].page_content, "two")


if __name__ == "__main__":
    unittest.main()
