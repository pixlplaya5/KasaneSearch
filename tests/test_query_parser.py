import unittest

from query_parser import parse_query


class QueryParserTests(unittest.TestCase):
    def test_exact_phrase_and_parenthesized_terms(self):
        parsed = parse_query('"Windows 98" (retro computer operating system)')
        self.assertEqual(parsed.exact_phrase, "Windows 98")
        self.assertEqual(parsed.terms, "retro computer operating system")
        self.assertEqual(parsed.search_query, '"Windows 98" retro computer operating system')

    def test_exact_phrase_without_parentheses(self):
        parsed = parse_query('"open source" search engine')
        self.assertEqual(parsed.search_query, '"open source" search engine')

    def test_default_prefix(self):
        parsed = parse_query("retro computers", default_prefix="MySearch")
        self.assertEqual(parsed.search_query, '"MySearch" retro computers')
        self.assertEqual(parsed.exact_phrase, "MySearch")

    def test_explicit_phrase_overrides_default_prefix(self):
        parsed = parse_query('"Amiga" computer', default_prefix="MySearch")
        self.assertEqual(parsed.search_query, '"Amiga" computer')

    def test_empty_query(self):
        self.assertEqual(parse_query("").search_query, "")


if __name__ == "__main__":
    unittest.main()
