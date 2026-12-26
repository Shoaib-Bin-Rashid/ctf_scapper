"""Offline test helpers: a fake site that answers session.get from fixtures, and a guard
that fails any test which would open a real connection."""
import json
from pathlib import Path
from urllib.parse import urlparse

import pytest
import requests

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(self, request, **kwargs):
        raise AssertionError(f"test tried to reach the network: {request.url}")
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", refuse)


@pytest.fixture
def no_sleep(monkeypatch):
    """Skip the back-off pauses between retries."""
    monkeypatch.setattr("time.sleep", lambda seconds: None)


def response(url, status=200, body=b"", headers=None):
    resp = requests.Response()
    resp.status_code = status
    resp.url = url
    resp.reason = "OK" if status < 400 else "Error"
    resp._content = body if isinstance(body, bytes) else json.dumps(body).encode()
    resp._content_consumed = True
    resp.headers.update(headers or {})
    return resp


class FakeSite:
    """Routes: full URL, or path with query, to a JSON value, bytes, or (status, body[, headers])."""

    def __init__(self, routes):
        self.routes = dict(routes)
        self.calls = []       # (url, kwargs) in call order

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        parsed = urlparse(url)
        key = parsed.path + ("?" + parsed.query if parsed.query else "")
        for candidate in (url, key, parsed.path):
            if candidate in self.routes:
                value = self.routes[candidate]
                if isinstance(value, Exception):
                    raise value
                if isinstance(value, tuple):
                    return response(url, *value)
                return response(url, 200, value)
        return response(url, 404, {"message": "not found"})

    def urls(self):
        return [url for url, _ in self.calls]

    def attach(self, scraper):
        scraper.session.get = self.get
        return self


@pytest.fixture
def make_scraper(tmp_path):
    from ctf_scraper import UniversalCTFScraper

    def build(url="https://ctf.example.test/challenges", routes=None, **kwargs):
        kwargs.setdefault("output_dir", str(tmp_path / "out"))
        kwargs.setdefault("max_workers", 2)
        scraper = UniversalCTFScraper(url=url, **kwargs)
        site = FakeSite(routes or {}).attach(scraper)
        return scraper, site

    return build
