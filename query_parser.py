"""Parse KasaneSearch's optional quoted-prefix query syntax."""
from __future__ import annotations

import re
from dataclasses import dataclass

# Example accepted form: "Windows 98" (retro computer operating system)
_LEADING_QUOTE = re.compile(r'^"((?:[^"\\]|\\.)*)"\s*(.*)$', re.DOTALL)


@dataclass(frozen=True)
class ParsedQuery:
    original: str
    search_query: str
    exact_phrase: str | None
    terms: str


def parse_query(raw_query: str, default_prefix: str = "") -> ParsedQuery:
    """Return a provider-ready query while preserving normal user syntax.

    A leading quoted phrase is retained as an exact phrase. If the rest of the
    input is wrapped in one pair of parentheses, those outer parentheses are
    removed. If no explicit quoted phrase is supplied, an optional configured
    default prefix is added as a quoted phrase.
    """
    original = (raw_query or "").strip()
    if len(original) > 300:
        original = original[:300]

    match = _LEADING_QUOTE.match(original)
    if match:
        phrase = match.group(1).replace('\\"', '"').strip()
        terms = match.group(2).strip()
        if len(terms) >= 2 and terms.startswith("(") and terms.endswith(")"):
            terms = terms[1:-1].strip()
        escaped_phrase = phrase.replace('"', '\\"')
        provider_query = f'"{escaped_phrase}"'
        if terms:
            provider_query += f" {terms}"
        return ParsedQuery(original, provider_query, phrase, terms)

    prefix = (default_prefix or "").strip().strip('"')
    if prefix:
        escaped_prefix = prefix.replace('"', '\\"')
        provider_query = f'"{escaped_prefix}"'
        if original:
            provider_query += f" {original}"
        return ParsedQuery(original, provider_query, prefix, original)

    return ParsedQuery(original, original, None, original)
