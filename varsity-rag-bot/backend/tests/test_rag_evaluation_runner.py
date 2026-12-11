import unittest

from backend.evals.run import _section_matches, _select_answer_cases


class EvaluationSelectionTests(unittest.TestCase):
    def test_section_match_ignores_the_document_title_prefix(self) -> None:
        self.assertTrue(
            _section_matches(
                "Admission Eligibility > For Undergraduate Admission Requirements",
                "Apply to Eastern University > Admission Eligibility > "
                "For Undergraduate Admission Requirements",
            )
        )

    def test_answer_sample_is_balanced_by_answerability_and_language(self) -> None:
        cases = [
            {
                "answerable": answerable,
                "input_language": language,
            }
            for language in ("en", "bn", "banglish")
            for answerable in (True, False)
            for _ in range(2)
        ]

        selected = _select_answer_cases(cases, 6)

        self.assertEqual(len(selected), 6)
        self.assertEqual(sum(case["answerable"] for case in selected), 3)
        self.assertEqual(
            {case["input_language"] for case in selected},
            {"en", "bn", "banglish"},
        )


if __name__ == "__main__":
    unittest.main()
