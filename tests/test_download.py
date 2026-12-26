"""File download, retry and credential scoping."""
import pytest
import requests

from .conftest import response

pytestmark = pytest.mark.usefixtures("no_sleep")


def test_size_mismatch_is_a_failure_and_leaves_no_file(make_scraper, tmp_path):
    truncated = (200, b"short", {"Content-Length": "5000"})
    scraper, site = make_scraper(routes={"/files/a/big.bin": truncated})
    assert scraper._download_file("/files/a/big.bin", tmp_path) is False
    assert len(site.calls) == 3
    assert not (tmp_path / "big.bin").exists()


def test_download_retries_after_connection_error(make_scraper, tmp_path):
    scraper, _ = make_scraper()
    attempts = []

    def flaky(url, **kwargs):
        attempts.append(url)
        if len(attempts) < 3:
            raise requests.exceptions.ConnectionError("reset")
        return response(url, 200, b"data")

    scraper.session.get = flaky
    assert scraper._download_file("/files/a/x.bin", tmp_path) is True
    assert (tmp_path / "x.bin").read_bytes() == b"data" and len(attempts) == 3


def test_download_gives_up_after_three_errors(make_scraper, tmp_path):
    scraper, site = make_scraper(routes={"/files/a/x.bin": requests.exceptions.Timeout("slow")})
    assert scraper._download_file("/files/a/x.bin", tmp_path) is False
    assert len(site.calls) == 3


def test_http_404_file_is_a_failure(make_scraper, tmp_path):
    scraper, _ = make_scraper()
    assert scraper._download_file("/files/a/missing.bin", tmp_path) is False
    assert list(tmp_path.iterdir()) == []


def test_file_name_comes_from_url_path_and_is_sanitized(make_scraper, tmp_path):
    scraper, _ = make_scraper(routes={"/files/a/we:ird.txt": b"1", "/files/b/": b"2"})
    assert scraper._download_file("/files/a/we:ird.txt?token=t&x=/y", tmp_path) is True
    assert scraper._download_file("/files/b/", tmp_path) is True
    assert sorted(p.name for p in tmp_path.iterdir()) == ["unnamed", "we_ird.txt"]


def test_existing_file_is_kept_with_skip_existing(make_scraper, tmp_path):
    (tmp_path / "x.bin").write_bytes(b"old")
    scraper, site = make_scraper(skip_existing=True, routes={"/files/a/x.bin": b"new"})
    assert scraper._download_file("/files/a/x.bin", tmp_path) is True
    assert (tmp_path / "x.bin").read_bytes() == b"old" and site.calls == []


def test_fetch_with_retry_returns_none_after_three_failures(make_scraper):
    scraper, site = make_scraper(routes={"/api/x": (500, {"message": "boom"})})
    assert scraper._fetch_with_retry("https://ctf.example.test/api/x") is None
    assert len(site.calls) == 3


def test_cookies_and_token_are_only_prepared_for_the_ctf_host(tmp_path):
    from ctf_scraper import UniversalCTFScraper
    scraper = UniversalCTFScraper("https://ctf.example.test/challenges", "session=s3cr3t",
                                  str(tmp_path), token="tok")

    def prepared(url, **kwargs):
        return scraper.session.prepare_request(requests.Request("GET", url, **kwargs)).headers

    own = prepared("https://ctf.example.test/api/v1/challenges")
    assert own["Cookie"] == "session=s3cr3t" and own["Authorization"] == "Bearer tok"
    for other in ("https://cdn.other.test/f.zip", "https://ctf.example.test.attacker.test/x"):
        assert "Cookie" not in prepared(other)
    assert "Authorization" not in prepared("https://cdn.other.test/f.zip", headers={"Authorization": None})


def test_tag_names_accepts_strings_and_objects():
    from ctf_scraper import UniversalCTFScraper
    assert UniversalCTFScraper._tag_names(["a", {"value": "b"}, {"name": "c"}, {}, ""]) == ["a", "b", "c"]
    assert UniversalCTFScraper._tag_names(None) == []
