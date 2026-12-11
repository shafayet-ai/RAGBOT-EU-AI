import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from langchain_core.documents import Document

from backend.app.core.rate_limit import SlidingWindowRateLimiter
from backend.app.services.academic import (
    build_academic_plan,
    calculate_cgpa,
    evaluate_academic_standing,
)
from backend.app.services.tuition import estimate_tuition, load_program_tuitions
from root.rag_retrieval import (
    _rerank_candidates,
    detect_query_language,
    normalize_query,
)


class TuitionEstimatorTests(unittest.TestCase):
    def test_loads_verified_spring_2027_programs(self) -> None:
        programs = load_program_tuitions()
        names = {p.name for p in programs}
        self.assertIn("B.Sc. in CSE", names)
        self.assertIn("BBA", names)
        self.assertIn("LL.B. (Hons.)", names)
        self.assertIn("MBA (Regular)", names)

    def test_cse_tuition_estimate_with_waiver_and_cap(self) -> None:
        est = estimate_tuition(
            "B.Sc. in CSE",
            combined_gpa=9.5,
            extra_waivers=["female", "siblings_spouse", "tribal"],
        )
        self.assertEqual(est["credit_hours"], 155)
        self.assertEqual(est["credit_rate"], 2750)
        self.assertEqual(est["base_tuition"], 426250)
        # 30% result + 30% extra -> capped at 50% for UG
        self.assertEqual(est["applied_waiver_percent"], 50)
        self.assertEqual(est["net_tuition"], 213125)
        self.assertEqual(est["effective_term"], "Spring 2027")

    def test_cse_gpa_10_without_fourth_subject_gets_100_percent(self) -> None:
        est = estimate_tuition(
            "B.Sc. in CSE",
            combined_gpa=10.0,
            without_fourth_subject=True,
        )
        self.assertEqual(est["applied_waiver_percent"], 100)
        self.assertEqual(est["net_tuition"], 0)
        self.assertEqual(est["estimated_total_cost"], est["non_tuition_fees"])

    def test_unknown_program_raises(self) -> None:
        with self.assertRaises(ValueError):
            estimate_tuition("Nonexistent Degree")


class AcademicAssistantTests(unittest.TestCase):
    def test_graduation_plan_and_standing(self) -> None:
        plan = build_academic_plan(
            "B.Sc. in CSE",
            completed_credits=77.5,
            current_semester=6,
            credits_per_semester=15.0,
            current_cgpa=3.75,
        )
        self.assertEqual(plan["required_credits"], 155)
        self.assertEqual(plan["remaining_credits"], 77.5)
        self.assertEqual(plan["progress_percent"], 50.0)
        self.assertEqual(plan["estimated_semesters_remaining"], 6)
        self.assertEqual(plan["standing"]["status"], "good_standing")
        self.assertIn("20%", plan["standing"]["sgpa_waiver_tier"])

    def test_probation_warning_below_2_50(self) -> None:
        standing = evaluate_academic_standing(2.25)
        self.assertEqual(standing["status"], "probation_risk")
        self.assertIn("2.50", standing["summary"])

    def test_cgpa_calculation(self) -> None:
        result = calculate_cgpa(
            [
                {"course_code": "CSE101", "credits": 3.0, "grade_point": 4.0},
                {"course_code": "MAT101", "credits": 3.0, "grade_point": 3.5},
            ],
            prior_credits=6.0,
            prior_cgpa=3.25,
        )
        self.assertEqual(result["semester_gpa"], 3.75)
        self.assertEqual(result["cumulative_cgpa"], 3.5)
        self.assertEqual(result["total_credits"], 12.0)


class MultilingualAndRerankTests(unittest.TestCase):
    def test_banglish_admission_query_detection_and_normalization(self) -> None:
        query = "CSE te admission nite ki ki lage?"
        self.assertEqual(detect_query_language(query), "banglish")
        normalized = normalize_query(query)
        self.assertIn("নিতে", normalized)
        self.assertIn("লাগে", normalized)

    def test_reranker_penalizes_archived_documents(self) -> None:
        archived = Document(
            page_content="CSE tuition fee policy",
            metadata={"chunk_id": "old", "document_title": "CSE Tuition", "status": "archived"},
        )
        current = Document(
            page_content="CSE tuition fee policy",
            metadata={"chunk_id": "new", "document_title": "CSE Tuition", "status": "current"},
        )
        reranked = _rerank_candidates("CSE tuition fee", [archived, current])
        self.assertEqual(reranked[0].metadata["chunk_id"], "new")


class RateLimiterTests(unittest.TestCase):
    def test_sliding_window_blocks_after_limit(self) -> None:
        limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
        with patch.dict(os.environ, {"RATE_LIMIT_ENABLED": "1"}):
            limiter.check("login:127.0.0.1")
            limiter.check("login:127.0.0.1")
            with self.assertRaises(HTTPException) as ctx:
                limiter.check("login:127.0.0.1")
            self.assertEqual(ctx.exception.status_code, 429)


if __name__ == "__main__":
    unittest.main()
