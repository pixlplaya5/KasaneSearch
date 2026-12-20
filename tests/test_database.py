import tempfile
import unittest
from pathlib import Path

from database import SearchCache


class SearchCacheTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = SearchCache(Path(directory) / "cache.sqlite3", ttl_seconds=30)
            payload = {"results": [{"title": "Example"}], "number_of_results": 1}
            cache.put("key", payload)
            self.assertEqual(cache.get("key"), payload)

    def test_disabled_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = SearchCache(Path(directory) / "cache.sqlite3", ttl_seconds=0)
            cache.put("key", {"results": []})
            self.assertIsNone(cache.get("key"))


if __name__ == "__main__":
    unittest.main()
