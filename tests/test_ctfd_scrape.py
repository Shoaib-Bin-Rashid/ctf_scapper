"""CTFd: full scrape against the JSON fixture, files included."""
import json

import pytest

from .conftest import load

pytestmark = pytest.mark.usefixtures("no_sleep")

ZIP = b"PK\x03\x04 synthetic archive"


def ctfd_routes():
    routes = load("ctfd.json")
    routes["/files/0a1b2c/app.zip"] = (200, ZIP, {"Content-Length": str(len(ZIP))})
    return routes


def test_detects_ctfd(make_scraper):
    scraper, _ = make_scraper(routes=ctfd_routes())
    assert scraper.detect_platform() == "ctfd"


def test_scrape_writes_challenges_files_and_manifest(make_scraper, tmp_path):
    scraper, site = make_scraper(routes=ctfd_routes())
    assert scraper.scrape() is True
    out = tmp_path / "out"

    text = (out / "Web" / "Baby SQLi" / "challenge.txt").read_text(encoding="utf-8")
    assert "Challenge : Baby SQLi" in text
    assert "Points    : 100" in text
    assert "Solves    : 42" in text
    assert "Tags      : sqli, easy" in text
    assert "Log in as\nadmin\n." in text and "<p>" not in text
    assert "/files/0a1b2c/app.zip?token=synthetic-token" in text

    assert (out / "Web" / "Baby SQLi" / "app.zip").read_bytes() == ZIP
    assert (out / "Crypto" / "RSA_ Warmup" / "challenge.txt").exists()   # ':' is not a safe file name
    assert not (out / "Misc").exists()                                    # detail call failed

    assert scraper.stats == {"total": 3, "success": 2, "failed": 1, "skipped": 0,
                             "downloaded_files": 1, "failed_files": 0}

    manifest = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert manifest["platform"] == "ctfd" and manifest["total"] == 2
    by_name = {c["name"]: c for c in manifest["challenges"]}
    assert by_name["Baby SQLi"]["tags"] == ["sqli", "easy"]
    assert by_name["RSA: Warmup"]["folder"] in ("Crypto/RSA_ Warmup", "Crypto\\RSA_ Warmup")

    state = json.loads((out / ".scraper_state.json").read_text())
    assert sorted(state["completed_challenges"]) == ["1", "2"]
    assert state["failed_challenges"] == ["3"]


def test_skip_existing_makes_no_detail_or_file_requests(make_scraper):
    scraper, _ = make_scraper(routes=ctfd_routes())
    scraper.scrape()
    again, site = make_scraper(routes=ctfd_routes(), skip_existing=True)
    assert again.scrape() is True
    assert again.stats["skipped"] == 2
    assert not any(u.endswith(("/challenges/1", "/challenges/2")) or "/files/" in u for u in site.urls())
    assert any(u.endswith("/challenges/3") for u in site.urls())     # the failed one is retried


def test_dry_run_lists_but_writes_nothing(make_scraper, tmp_path, capsys):
    scraper, site = make_scraper(routes=ctfd_routes(), dry_run=True)
    assert scraper.scrape() is True
    assert "Baby SQLi (Web)" in capsys.readouterr().out
    assert not (tmp_path / "out").exists()
    assert all(u.endswith(("/api/v1/challs", "/api/v1/challenges")) for u in site.urls())


def test_empty_event_succeeds_with_empty_manifest(make_scraper, tmp_path):
    scraper, _ = make_scraper(routes={"/api/v1/challenges": {"success": True, "data": []}})
    assert scraper.scrape() is True
    assert json.loads((tmp_path / "out" / "index.json").read_text())["total"] == 0


def test_success_false_listing_fails(make_scraper):
    scraper, _ = make_scraper(routes={"/api/v1/challenges": {"success": False}})
    assert scraper.scrape_ctfd() is False


def test_login_page_instead_of_json_is_unknown_platform(make_scraper):
    html = (200, b"<html><body>Please log in</body></html>", {"Content-Type": "text/html"})
    scraper, _ = make_scraper(routes={"/api/v1/challenges": html, "/api/v1/challs": html,
                                      "/api/challenges/": html, "/api/challenges.php": html})
    assert scraper.detect_platform() == "unknown"
    assert scraper.scrape() is False


def test_http_403_listing_fails(make_scraper):
    scraper, _ = make_scraper(routes={"/api/v1/challenges": (403, {"message": "forbidden"})})
    assert scraper.scrape_ctfd() is False
