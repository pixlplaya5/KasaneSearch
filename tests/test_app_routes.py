"""Regression tests for public search-category URLs and Flask endpoints."""
import unittest
from urllib.parse import parse_qs, urlparse

from app import app


class SearchDispatchRouteTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def test_each_category_redirects_to_its_registered_route(self):
        expected_paths = {
            "web": "/web",
            "images": "/images",
            "videos": "/videos",
            "audio": "/audio",
        }

        for category, expected_path in expected_paths.items():
            with self.subTest(category=category):
                response = self.client.get(
                    "/search",
                    query_string={
                        "q": '"retro computers" (DOS)',
                        "category": category,
                        "safesearch": "strict",
                    },
                )
                self.assertEqual(response.status_code, 302)
                target = urlparse(response.headers["Location"])
                self.assertEqual(target.path, expected_path)
                self.assertEqual(
                    parse_qs(target.query).get("q"),
                    ['"retro computers" (DOS)'],
                )
                self.assertEqual(parse_qs(target.query).get("safesearch"), ["strict"])

    def test_image_dispatch_preserves_date_range(self):
        response = self.client.get(
            "/search",
            query_string={
                "q": "new camera",
                "category": "images",
                "date_range": "month",
            },
        )
        self.assertEqual(response.status_code, 302)
        target = urlparse(response.headers["Location"])
        self.assertEqual(target.path, "/images")
        self.assertEqual(parse_qs(target.query).get("date_range"), ["month"])

    def test_date_range_is_not_forwarded_for_other_categories(self):
        response = self.client.get(
            "/search",
            query_string={
                "q": "new camera",
                "category": "web",
                "date_range": "month",
            },
        )
        self.assertEqual(response.status_code, 302)
        target = urlparse(response.headers["Location"])
        self.assertNotIn("date_range", parse_qs(target.query))

    def test_unknown_category_falls_back_to_web_route(self):
        response = self.client.get(
            "/search", query_string={"q": "test", "category": "unknown"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(urlparse(response.headers["Location"]).path, "/web")


if __name__ == "__main__":
    unittest.main()
