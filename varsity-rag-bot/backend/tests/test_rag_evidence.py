import unittest

from langchain_core.documents import Document

from root.rag_evidence import (
    ClaimReview,
    DraftClaim,
    claims_with_verifiable_quotes,
    format_cited_answer,
    reviewed_claims,
)


class EvidenceValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.document = Document(
            page_content="CSE applicants must have Physics and Mathematics.",
            metadata={"chunk_id": "cse-requirement"},
        )

    def test_claim_requires_a_real_evidence_id_and_verbatim_quote(self) -> None:
        claims = [
            DraftClaim(
                text="CSE applicants need Physics and Mathematics.",
                evidence_id="cse-requirement",
                quote="CSE applicants must have Physics and Mathematics.",
            ),
            DraftClaim(
                text="CSE requires Chemistry.",
                evidence_id="cse-requirement",
                quote="CSE applicants must have Chemistry.",
            ),
            DraftClaim(
                text="CSE requires Physics.",
                evidence_id="missing-evidence",
                quote="CSE applicants must have Physics.",
            ),
        ]

        supported = claims_with_verifiable_quotes(claims, [self.document])

        self.assertEqual(len(supported), 1)
        self.assertEqual(supported[0].evidence_id, "cse-requirement")

    def test_short_exact_quote_is_valid_for_a_program_abbreviation(self) -> None:
        document = Document(
            page_content="Bachelor of Business Administration (BBA)",
            metadata={"chunk_id": "bba-program"},
        )
        claim = DraftClaim(
            text="The university offers a BBA program.",
            evidence_id="bba-program",
            quote="BBA",
        )

        supported = claims_with_verifiable_quotes([claim], [document])

        self.assertEqual(len(supported), 1)
        self.assertEqual(supported[0].quote, "BBA")

    def test_only_reviewed_claims_are_returned_and_cited(self) -> None:
        claims = claims_with_verifiable_quotes(
            [
                DraftClaim(
                    text="CSE needs Physics and Mathematics.",
                    evidence_id="cse-requirement",
                    quote="CSE applicants must have Physics and Mathematics.",
                ),
                DraftClaim(
                    text="A separate fact.",
                    evidence_id="cse-requirement",
                    quote="CSE applicants must have Physics and Mathematics.",
                ),
            ],
            [self.document],
        )

        supported = reviewed_claims(
            claims,
            ClaimReview(supported_claim_indices=[0, 100]),
        )
        answer = format_cited_answer(
            supported,
            {"cse-requirement": 1},
        )

        self.assertEqual(len(supported), 1)
        self.assertEqual(answer, "CSE needs Physics and Mathematics. [1]")


if __name__ == "__main__":
    unittest.main()
