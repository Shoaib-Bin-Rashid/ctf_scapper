"""Browser-mode HTML parsers, run on a saved page through a BeautifulSoup stand-in for a Playwright page."""
from pathlib import Path

from bs4 import BeautifulSoup

from ctf_scraper import BrowserFallbackScraper

PAGE = (Path(__file__).parent / "fixtures" / "challenges_page.html").read_text(encoding="utf-8")


class FakeElement:
    def __init__(self, node):
        self.node = node

    def query_selector(self, selector):
        found = self.node.select_one(selector)
        return FakeElement(found) if found else None

    def query_selector_all(self, selector):
        return [FakeElement(n) for n in self.node.select(selector)]

    def inner_text(self):
        return self.node.get_text()


class FakePage(FakeElement):
    def __init__(self, html):
        super().__init__(BeautifulSoup(html, "html.parser"))
        self.html = html

    def content(self):
        return self.html

    def wait_for_selector(self, selector, timeout=None):
        assert self.node.select(selector)


def scraper(tmp_path):
    return BrowserFallbackScraper("https://ctf.example.test", str(tmp_path))


def test_ctfd_page_is_recognised(tmp_path):
    assert scraper(tmp_path)._detect_platform_from_page(FakePage(PAGE), "https://ctf.example.test/challenges") == "ctfd"
    assert scraper(tmp_path)._detect_platform_from_page(FakePage("<p>hi</p>"), "https://x.test/") == "unknown"
    assert scraper(tmp_path)._detect_platform_from_page(FakePage("<p>hi</p>"), "https://play.picoctf.org/") == "picoctf"


def test_ctfd_cards_give_name_and_category(tmp_path):
    found = scraper(tmp_path)._scrape_from_html(FakePage(PAGE), "ctfd")
    assert [(c["name"], c["category"]) for c in found] == [
        ("Baby SQLi", "Web"), ("RSA: Warmup", "Crypto"), ("No Category", "Misc")]   # the nameless card is dropped


def test_page_without_challenges_gives_empty_list(tmp_path):
    assert scraper(tmp_path)._scrape_from_html(FakePage("<main><p>Nothing here</p></main>"), "generic") == []
    assert scraper(tmp_path)._scrape_from_html(FakePage("<main><p>Nothing here</p></main>"), "picoctf") == []


def test_generic_page_uses_first_line_of_repeated_items(tmp_path):
    items = "".join(f"<li>Task {i}\n100 pts</li>" for i in range(6))
    found = scraper(tmp_path)._scrape_from_html(FakePage(f"<ul>{items}</ul>"), "generic")
    assert [c["name"] for c in found] == [f"Task {i}" for i in range(6)]


def test_saved_stub_says_it_is_names_only(tmp_path):
    s = scraper(tmp_path)
    s._save_challenges([{"name": "RSA: Warmup", "category": "Crypto", "platform": "ctfd"}])
    text = (tmp_path / "Crypto" / "RSA_ Warmup" / "challenge.txt").read_text(encoding="utf-8")
    assert "Challenge: RSA: Warmup" in text and "browser fallback" in text
