"""Regression tests for public search-category URLs and Flask endpoints."""
import unittest
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from app import app


class SearchDispatchRouteTests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def test_favicon_is_served_from_static_directory(self):
        response = self.client.get("/favicon.ico")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/x-icon")
        self.assertEqual(response.data[:4], b"\x00\x00\x01\x00")
        response.close()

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

    def test_empty_query_searches_only_the_configured_prefix(self):
        settings = {
            "default_prefix": "configured phrase",
            "default_safesearch": "moderate",
            "results_per_page": 20,
            "cache_ttl_seconds": 300,
            "site_name": "KasaneSearch",
            "show_result_engine": True,
        }
        payload = {"results": [], "number_of_results": 0, "suggestions": []}

        with patch("app.load_settings", return_value=settings), patch(
            "app.get_cache"
        ) as get_cache, patch("app.client.search", return_value=payload) as search:
            get_cache.return_value.get.return_value = None
            response = self.client.get("/search", follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        search.assert_called_once_with(
            '"configured phrase"',
            "web",
            safesearch="moderate",
            page=1,
            limit=20,
            date_range="",
        )


if __name__ == "__main__":
    unittest.main()
