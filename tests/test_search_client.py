import unittest

from search_client import SearxngClient, normalize_result


class FakeResponse:
    def __init__(self, payload=None):
        self.payload = payload or {"results": [], "number_of_results": 0}

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self):
        self.headers = {}
        self.last_request = None

    def get(self, url, params, timeout):
        self.last_request = {"url": url, "params": params, "timeout": timeout}
        return FakeResponse(self.payload if hasattr(self, "payload") else None)


class NormalizeResultTests(unittest.TestCase):
    def test_normalizes_standard_result(self):
        result = normalize_result({
            "title": "Example",
            "url": "https://example.com/page",
            "content": "A result description",
            "img_src": "https://example.com/image.jpg",
            "engine": "example-engine",
        })
        self.assertEqual(result["title"], "Example")
        self.assertEqual(result["url"], "https://example.com/page")
        self.assertEqual(result["image"], "https://example.com/image.jpg")

    def test_rejects_non_http_links(self):
        result = normalize_result({"title": "Bad", "url": "javascript:alert(1)"})
        self.assertEqual(result["url"], "")


class ImageDateFilterTests(unittest.TestCase):
    def setUp(self):
        self.client = SearxngClient("http://localhost:8080")
        self.client.session = FakeSession()

    def test_image_search_passes_date_range_to_searxng(self):
        self.client.search("cats", "images", date_range="month")
        self.assertEqual(self.client.session.last_request["params"]["time_range"], "month")

    def test_date_range_is_not_sent_for_web_search(self):
        self.client.search("cats", "web", date_range="month")
        self.assertNotIn("time_range", self.client.session.last_request["params"])

    def test_invalid_date_range_is_ignored(self):
        self.client.search("cats", "images", date_range="tomorrow")
        self.assertNotIn("time_range", self.client.session.last_request["params"])

    def test_cache_key_includes_date_range(self):
        anytime = self.client.cache_key("cats", "images", "moderate", 1)
        monthly = self.client.cache_key("cats", "images", "moderate", 1, "month")
        self.assertNotEqual(anytime, monthly)

    def test_cache_key_version_invalidates_previous_empty_cache_entries(self):
        current = self.client.cache_key("cats", "web", "moderate", 1)
        old_style = __import__("hashlib").sha256(
            "\0".join(("cats", "web", "moderate", "1", "")).encode("utf-8")
        ).hexdigest()
        self.assertNotEqual(current, old_style)

    def test_returns_unresponsive_engine_details(self):
        self.client.session.payload = {
            "results": [],
            "number_of_results": 0,
            "unresponsive_engines": [["duckduckgo", "CAPTCHA"], ["bing", "timeout"]],
        }
        payload = self.client.search("example query", "web")
        self.assertEqual(
            payload["engine_failures"],
            [
                {"name": "duckduckgo", "reason": "CAPTCHA"},
                {"name": "bing", "reason": "timeout"},
            ],
        )


if __name__ == "__main__":
    unittest.main()
