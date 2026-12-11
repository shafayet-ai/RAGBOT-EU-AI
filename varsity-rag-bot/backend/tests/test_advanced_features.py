import io
import unittest
import zipfile

from backend.app.api.v1.endpoints.productivity import detect_timetable_conflicts
from backend.app.main import _local_conversation_answer
from backend.app.services.admission import check_admission_eligibility
from backend.app.services.policy_diff import compare_policy_texts
from backend.app.services.user_docs import extract_document_chunks, rank_user_chunks
from root.rag_retrieval import classify_query_intent


def _make_sample_docx(paragraphs: list[str]) -> bytes:
    buf = io.BytesIO()
    body = "".join(
        f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


class IntentClassificationTests(unittest.TestCase):
    def test_classifies_university_intents(self) -> None:
        self.assertEqual(classify_query_intent("What is the CSE tuition fee?"), "tuition")
        self.assertEqual(classify_query_intent("CSE te vorti hote ki lage?"), "admission")
        self.assertEqual(classify_query_intent("How do I get a merit waiver?"), "scholarship")
        self.assertEqual(classify_query_intent("Where is the Ashulia campus located?"), "campus")
        self.assertEqual(classify_query_intent("Which programs are offered?"), "program")


class AdmissionEligibilityTests(unittest.TestCase):
    def test_cse_eligible_with_physics_and_math(self) -> None:
        res = check_admission_eligibility(
            program="B.Sc. in CSE",
            education_track="ssc_hsc",
            ssc_gpa=4.5,
            hsc_gpa=4.25,
            has_physics_and_math=True,
        )
        self.assertTrue(res["eligible"])
        self.assertEqual(res["missing_requirements"], [])

    def test_cse_ineligible_without_physics_and_math(self) -> None:
        res = check_admission_eligibility(
            program="B.Sc. in CSE",
            education_track="ssc_hsc",
            ssc_gpa=4.5,
            hsc_gpa=4.25,
            has_physics_and_math=False,
        )
        self.assertFalse(res["eligible"])
        self.assertTrue(any("Physics and Mathematics" in m for m in res["missing_requirements"]))

    def test_emba_requires_honors_or_experience(self) -> None:
        fail = check_admission_eligibility(
            program="EMBA",
            education_track="graduate",
            bachelor_cgpa=3.1,
            has_four_year_honors=False,
            work_experience_years=1.0,
        )
        self.assertFalse(fail["eligible"])
        ok = check_admission_eligibility(
            program="EMBA",
            education_track="graduate",
            bachelor_cgpa=3.1,
            has_four_year_honors=False,
            work_experience_years=2.5,
        )
        self.assertTrue(ok["eligible"])

    def test_freedom_fighter_ward_combined_5(self) -> None:
        res = check_admission_eligibility(
            program="BBA",
            education_track="ssc_hsc",
            ssc_gpa=2.5,
            hsc_gpa=2.5,
            freedom_fighter_ward=True,
        )
        self.assertTrue(res["eligible"])


class UserDocumentsAndDiffTests(unittest.TestCase):
    def test_extracts_docx_and_ranks_chunks(self) -> None:
        docx_bytes = _make_sample_docx(
            [
                "CSE 301 Operating Systems Syllabus.",
                "Grading policy: Midterm 30%, Final 40%, Lab 30%.",
            ]
        )
        pages, chunks = extract_document_chunks("syllabus.docx", docx_bytes)
        self.assertEqual(pages, 1)
        self.assertGreaterEqual(len(chunks), 1)
        top = rank_user_chunks("What is the grading policy?", chunks, top_k=2)
        self.assertIn("Midterm 30%", top[0]["content"])

    def test_policy_diff_detects_added_removed_modified(self) -> None:
        diff = compare_policy_texts(
            left_label="Policy 2025",
            left_text="Minimum GPA is 2.00.\nApplication fee is BDT 500.\nOld clause.",
            right_label="Policy 2026",
            right_text="Minimum GPA is 2.50.\nApplication fee is BDT 500.\nNew online rule.",
        )
        self.assertEqual(diff["modified_count"], 2)
        self.assertEqual(diff["modified"][0]["before"], "Minimum GPA is 2.00.")
        self.assertEqual(diff["modified"][0]["after"], "Minimum GPA is 2.50.")


class TimetableConflictTests(unittest.TestCase):
    def test_detects_overlapping_classes_on_same_day(self) -> None:
        conflicts = detect_timetable_conflicts(
            [
                {"course_code": "CSE101", "day_of_week": "Sunday", "start_time": "09:00", "end_time": "10:30"},
                {"course_code": "MAT101", "day_of_week": "Sunday", "start_time": "10:00", "end_time": "11:30"},
                {"course_code": "ENG101", "day_of_week": "Monday", "start_time": "09:00", "end_time": "10:30"},
            ]
        )
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["day_of_week"], "Sunday")


class ConversationalReplyTests(unittest.TestCase):
    def test_handles_casual_capability_and_identity_phrases(self) -> None:
        reply = _local_conversation_answer("what can u do for me?", "en")
        self.assertIsNotNone(reply)
        assert reply is not None
        self.assertIn("Eastern University", reply)

        identity = _local_conversation_answer("who r u?", "en")
        self.assertIsNotNone(identity)

        thanks = _local_conversation_answer("thanks a lot!", "en")
        self.assertIsNotNone(thanks)


if __name__ == "__main__":
    unittest.main()
