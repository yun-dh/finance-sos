"""Build the trusted financial-domain registry from FSS FINE's public registry.

The registry is an offline safety allow-list. It must be refreshed deliberately,
not queried while a user is waiting for an analysis result.
"""

from __future__ import annotations

import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import httpx


FINE_LIST_URL = "https://fine.fss.or.kr/fine/fncco/systemFncCo/list.do"
DEFAULT_OUTPUT = Path(__file__).parents[1] / "data" / "trusted_financial_domains.json"
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:"
    r"(?:02|0[3-6]\d|070|050[2-8]|060|080)\s*[-)]?\s*\d{3,4}\s*-?\s*\d{4}"
    r"|1[568]\d{2}\s*-?\s*\d{4}"
    r")(?!\d)"
)


class _FineRowsParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._in_tbody = False
        self._in_td = False
        self._in_anchor = False
        self._current_row: list[dict[str, str]] = []
        self._current_cell: dict[str, str] | None = None
        self.rows: list[list[dict[str, str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "tbody":
            self._in_tbody = True
        elif self._in_tbody and tag == "tr":
            self._current_row = []
        elif self._in_tbody and tag == "td":
            self._in_td = True
            self._current_cell = {"text": "", "href": ""}
        elif self._in_td and tag == "a":
            self._in_anchor = True
            if self._current_cell is not None:
                self._current_cell["href"] = attributes.get("href") or ""

    def handle_data(self, data: str) -> None:
        if self._in_td and self._current_cell is not None:
            self._current_cell["text"] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "tbody":
            self._in_tbody = False
        elif self._in_tbody and tag == "a":
            self._in_anchor = False
        elif self._in_tbody and tag == "td":
            self._in_td = False
            if self._current_cell is not None:
                self._current_row.append(
                    {
                        "text": " ".join(self._current_cell["text"].split()),
                        "href": self._current_cell["href"],
                    }
                )
            self._current_cell = None
        elif self._in_tbody and tag == "tr" and self._current_row:
            self.rows.append(self._current_row)
            self._current_row = []


def _normalized_domain(url: str) -> str | None:
    parsed = urlsplit(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    return parsed.hostname.lower().removeprefix("www.")


def _normalized_phone_numbers(text: str) -> list[str]:
    numbers: list[str] = []
    for match in PHONE_PATTERN.findall(text):
        digits = re.sub(r"\D", "", match)
        if digits not in numbers:
            numbers.append(digits)
    return numbers


def extract_domains_from_fine_html(page_html: str) -> list[dict[str, str]]:
    """Extract organization/homepage pairs from one FINE listing page."""
    parser = _FineRowsParser()
    parser.feed(page_html)
    records: list[dict[str, str]] = []
    for row in parser.rows:
        if len(row) < 3:
            continue
        organization = row[1]["text"]
        domain = _normalized_domain(row[2]["href"])
        if organization and domain:
            records.append(
                {
                    "domain": domain,
                    "organization": organization,
                    "phone_numbers": _normalized_phone_numbers(row[3]["text"]) if len(row) > 3 else [],
                }
            )
    return records


def _last_page_index(page_html: str) -> int:
    matches = re.findall(r"javascript:fnSearch\((\d+)\)", page_html)
    return max(map(int, matches), default=1)


def _fetch_page(client: httpx.Client, page_index: int) -> str:
    response = client.get(
        FINE_LIST_URL,
        params={"menuNo": "900038", "pageIndex": str(page_index)},
    )
    response.raise_for_status()
    return response.text


def build_registry(page_htmls: list[str]) -> list[dict[str, str]]:
    records: dict[tuple[str, str], dict[str, object]] = {}
    for page_html in page_htmls:
        for record in extract_domains_from_fine_html(page_html):
            key = (record["domain"], record["organization"])
            existing = records.setdefault(
                key,
                {
                    "domain": record["domain"],
                    "organization": record["organization"],
                    "phone_numbers": [],
                },
            )
            phones = existing["phone_numbers"]
            assert isinstance(phones, list)
            for phone in record["phone_numbers"]:
                if phone not in phones:
                    phones.append(phone)
    return sorted(records.values(), key=lambda record: (str(record["domain"]), str(record["organization"])))  # type: ignore[return-value]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-pages", type=int, default=None)
    args = parser.parse_args()

    headers = {"User-Agent": "Finance-SOS registry updater (public FINE source)"}
    with httpx.Client(headers=headers, follow_redirects=True, timeout=20.0) as client:
        first_page = _fetch_page(client, 1)
        total_pages = _last_page_index(first_page)
        if args.max_pages is not None:
            total_pages = min(total_pages, args.max_pages)
        pages = [first_page]
        for page_index in range(2, total_pages + 1):
            pages.append(_fetch_page(client, page_index))

    registry = build_registry(pages)
    args.output.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(registry)} official domains from {total_pages} FINE pages to {args.output}")


if __name__ == "__main__":
    main()
