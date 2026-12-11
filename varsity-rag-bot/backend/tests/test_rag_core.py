import unittest
from unittest.mock import Mock, patch

from groq import RateLimitError
from httpx import Request, Response
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from root.rag_core import (
    _best_effort_result,
    _build_review_prompt,
    _create_chat_model,
    load_rag_chain,
)
from root.rag_evidence import ClaimReview, DraftAnswer, DraftClaim


class RagPromptTests(unittest.TestCase):
    def test_claim_review_includes_a_user_message(self) -> None:
        messages = _build_review_prompt().format_messages(
            input="Which subjects are required?",
            claims="Claim: Physics is required.",
        )

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].type, "system")
        self.assertEqual(messages[1].type, "human")
        self.assertIn("Which subjects are required?", messages[1].content)

    def test_chat_model_does_not_retry_rate_limited_requests(self) -> None:
        with patch("root.rag_core.ChatGroq") as chat_groq:
            _create_chat_model()

        chat_groq.assert_called_once_with(
            model="qwen/qwen3.8-27b",
            temperature=0,
            max_retries=0,
        )

    def test_best_effort_answer_is_unverified_and_uses_retrieved_evidence_ids(
        self,
    ) -> None:
        document = Document(
            page_content="The program requires 155 credits.",
            metadata={"chunk_id": "cse-curriculum"},
        )
        result = _best_effort_result(
            "Show me the CSE curriculum.",
            [
                DraftClaim(
                    text="The CSE program requires 155 credits.",
                    evidence_id="cse-curriculum",
                    quote="Some non-matching quote.",
                ),
                DraftClaim(
                    text="An unrelated claim.",
                    evidence_id="missing-document",
                    quote="Some non-matching quote.",
                ),
            ],
            [document],
            "English",
            "en",
        )

        self.assertIn("Best-effort answer (not fully verified)", result["answer"])
        self.assertIn("The CSE program requires 155 credits.", result["answer"])
        self.assertNotIn("An unrelated claim.", result["answer"])
        self.assertEqual(result["citation_order"], [])
        self.assertFalse(result["grounded"])
        self.assertFalse(result["abstained"])

    def test_rag_chain_returns_best_effort_when_quote_cannot_be_verified(
        self,
    ) -> None:
        query = "Show me the CSE curriculum."
        document = Document(
            page_content="The program requires 155 credits.",
            metadata={"chunk_id": "cse-curriculum"},
        )
        draft = DraftAnswer(
            claims=[
                DraftClaim(
                    text="The CSE program requires 155 credits.",
                    evidence_id="cse-curriculum",
                    quote="A quote that does not match.",
                )
            ]
        )
        chat_model = Mock()
        chat_model.with_structured_output.side_effect = [
            RunnableLambda(lambda _: draft),
            RunnableLambda(
                lambda _: ClaimReview(supported_claim_indices=[])
            ),
        ]
        retriever = Mock()
        retriever.retrieve.return_value = [document]
        load_rag_chain.cache_clear()
        try:
            with (
                patch("root.rag_core._create_chat_model", return_value=chat_model),
                patch("root.rag_core.load_retriever", return_value=retriever),
            ):
                result = load_rag_chain("English").invoke({"input": query})
        finally:
            load_rag_chain.cache_clear()

        self.assertIn("The CSE program requires 155 credits.", result["answer"])
        self.assertFalse(result["grounded"])
        self.assertFalse(result["abstained"])
        self.assertEqual(chat_model.with_structured_output.call_count, 2)

    def test_rag_chain_uses_six_evidence_chunks_for_answer_generation(self) -> None:
        query = "What does this program require?"
        documents = [
            Document(
                page_content=f"Program detail {index}.",
                metadata={"chunk_id": f"program-detail-{index}"},
            )
            for index in range(6)
        ]
        draft = DraftAnswer(
            claims=[
                DraftClaim(
                    text="The program requires detail 5.",
                    evidence_id="program-detail-5",
                    quote="Program detail 5.",
                )
            ]
        )
        chat_model = Mock()
        chat_model.with_structured_output.side_effect = [
            RunnableLambda(lambda _: draft),
            RunnableLambda(
                lambda _: ClaimReview(supported_claim_indices=[0])
            ),
        ]
        retriever = Mock()
        retriever.retrieve.return_value = documents
        load_rag_chain.cache_clear()
        try:
            with (
                patch("root.rag_core._create_chat_model", return_value=chat_model),
                patch("root.rag_core.load_retriever", return_value=retriever),
            ):
                result = load_rag_chain("English").invoke({"input": query})
        finally:
            load_rag_chain.cache_clear()

        retriever.retrieve.assert_called_once_with(
            query, mode="final", top_k=6, candidate_k=20
        )
        self.assertIn("The program requires detail 5.", result["answer"])
        self.assertEqual(len(result["context"]), 6)

    def test_rag_chain_returns_best_effort_when_review_is_rate_limited(
        self,
    ) -> None:
        query = "Show me the CSE curriculum."
        document = Document(
            page_content="The program requires 155 credits.",
            metadata={"chunk_id": "cse-curriculum"},
        )
        draft = DraftAnswer(
            claims=[
                DraftClaim(
                    text="The CSE program requires 155 credits.",
                    evidence_id="cse-curriculum",
                    quote="155 credits",
                )
            ]
        )
        rate_limit = RateLimitError(
            "Rate limit reached",
            response=Response(
                429,
                request=Request("POST", "https://api.groq.com"),
            ),
            body=None,
        )

        def rate_limited_review(_: object) -> ClaimReview:
            raise rate_limit

        chat_model = Mock()
        chat_model.with_structured_output.side_effect = [
            RunnableLambda(lambda _: draft),
            RunnableLambda(rate_limited_review),
        ]
        retriever = Mock()
        retriever.retrieve.return_value = [document]
        load_rag_chain.cache_clear()
        try:
            with (
                patch("root.rag_core._create_chat_model", return_value=chat_model),
                patch("root.rag_core.load_retriever", return_value=retriever),
            ):
                result = load_rag_chain("English").invoke({"input": query})
        finally:
            load_rag_chain.cache_clear()

        self.assertIn("The CSE program requires 155 credits.", result["answer"])
        self.assertFalse(result["grounded"])
        self.assertFalse(result["abstained"])


if __name__ == "__main__":
    unittest.main()
