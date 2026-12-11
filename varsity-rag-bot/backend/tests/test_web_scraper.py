import unittest
from unittest.mock import patch

from root import web_scraper


class WebScraperTests(unittest.TestCase):
    def test_loading_placeholder_is_not_saved_as_a_source_document(self) -> None:
        target = web_scraper._target("admission/tuition-fees", "tuition")
        page = (
            "<html><head><title>Tuition Fees</title></head>"
            "<body><main>Loading...</main></body></html>"
        )

        with (
            web_scraper.build_session() as session,
            patch.object(web_scraper, "fetch_html", return_value=page),
            patch.object(web_scraper, "save_document") as save_document,
        ):
            result = web_scraper.scrape_target(session, target)

        self.assertEqual(result.status, "Skipped")
        self.assertIsNone(result.output_path)
        save_document.assert_not_called()


if __name__ == "__main__":
    unittest.main()
