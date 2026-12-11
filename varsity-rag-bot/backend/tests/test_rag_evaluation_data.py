import json
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = PROJECT_ROOT / "backend" / "evals" / "cases.json"


class EvaluationDatasetTests(unittest.TestCase):
    def test_dataset_has_90_language_variants_and_traceable_evidence(self) -> None:
        dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        cases = dataset["cases"]
        variants = [
            query
            for case in cases
            for query in case["queries"].values()
        ]

        self.assertEqual(len(cases), 30)
        self.assertEqual(len(variants), 90)
        self.assertEqual(sum(case["answerable"] for case in cases), 22)
        self.assertEqual(sum(not case["answerable"] for case in cases), 8)
        self.assertTrue(
            all(
                set(case["queries"]) == {"en", "bn", "banglish"}
                for case in cases
            )
        )

        for case in cases:
            if not case["answerable"]:
                self.assertIsNone(case["gold_source"])
                self.assertIsNone(case["gold_quote"])
                continue
            source = (
                PROJECT_ROOT
                / "data"
                / "raw"
                / "scraped"
                / case["gold_source"]
            )
            self.assertIn(case["gold_quote"], source.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
