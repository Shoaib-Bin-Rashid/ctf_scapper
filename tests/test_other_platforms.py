"""rCTF, picoCTF and the Mellivora-style endpoint against JSON fixtures."""
import json

from .conftest import load

BLOB = b"\x1f\x8b synthetic tarball"
NOTES = b"notes\n"


def rctf_routes():
    return {
        "/api/v1/challs": load("rctf.json"),
        "https://files.cdn.test/uploads/9f8e7d/blob": BLOB,
        "/uploads/local/notes.txt": NOTES,
    }


def test_rctf_detected_and_scraped(make_scraper, tmp_path):
    scraper, site = make_scraper(url="https://rctf.example.test", routes=rctf_routes(), token="synthetic")
    assert scraper.detect_platform() == "rctf"
    assert scraper.scrape() is True
    out = tmp_path / "out"
    assert (out / "pwn" / "ret2win" / "ret2win.tar.gz").read_bytes() == BLOB      # saved under the listed name
    assert (out / "pwn" / "ret2win" / "notes.txt").read_bytes() == NOTES
    text = (out / "pwn" / "ret2win" / "challenge.txt").read_text(encoding="utf-8")
    assert "Author    : setter" in text and "win()" in text and "<code>" not in text
    manifest = json.loads((out / "index.json").read_text())
    assert {c["name"] for c in manifest["challenges"]} == {"ret2win", "sanity"}
    assert scraper.stats["downloaded_files"] == 2


def test_rctf_token_is_not_sent_to_another_host(make_scraper):
    scraper, site = make_scraper(url="https://rctf.example.test", routes=rctf_routes(), token="synthetic")
    assert scraper.session.headers["Authorization"] == "Bearer synthetic"
    scraper.scrape_rctf()
    headers = {url: kwargs.get("headers") for url, kwargs in site.calls}
    assert headers["https://files.cdn.test/uploads/9f8e7d/blob"] == {"Authorization": None}
    assert headers["https://rctf.example.test/uploads/local/notes.txt"] is None


def test_rctf_missing_token_is_reported(make_scraper, tmp_path):
    bad = (401, {"kind": "badToken", "message": "The token provided is invalid."})
    scraper, _ = make_scraper(url="https://rctf.example.test", routes={"/api/v1/challs": bad})
    assert scraper.detect_platform() == "rctf"
    assert scraper.scrape_rctf() is False
    assert not (tmp_path / "out" / "index.json").exists()


def test_picoctf_pagination_details_and_files(make_scraper, tmp_path):
    routes = load("picoctf.json")
    routes["/api/challenges/"] = routes["/api/challenges/?page=1"]
    routes["/static/abc123/flag"] = b"synthetic flag file\n"
    scraper, site = make_scraper(url="https://pico.example.test/practice", routes=routes)
    assert scraper.detect_platform() == "picoctf"
    assert scraper.scrape() is True
    out = tmp_path / "out"

    assert scraper.stats["total"] == 5 and scraper.stats["success"] == 5
    assert sum(1 for u in site.urls() if "?page=" in u) == 3
    cat = out / "General Skills" / "Obedient Cat"
    text = (cat / "challenge.txt").read_text(encoding="utf-8")
    assert "Category: General Skills" in text and "Tags: beginner" in text
    assert "This file has a flag in plain sight." in text and "<a" not in text
    assert "1. Any hints about entering a command into the Terminal?" in text
    assert "2. cat it" in text
    assert (cat / "files" / "flag").read_bytes() == b"synthetic flag file\n"
    assert (out / "General Skills" / "Static ain't always noise" / "challenge.txt").exists()

    manifest = json.loads((out / "index.json").read_text())
    assert manifest["total"] == 5
    assert {c["category"] for c in manifest["challenges"]} == {"General Skills", "Cryptography"}


def test_picoctf_domain_shortcut_needs_no_request(make_scraper):
    scraper, site = make_scraper(url="https://play.picoctf.org/practice")
    assert scraper.detect_platform() == "picoctf"
    assert site.calls == []


def test_mellivora_style_endpoint(make_scraper, tmp_path):
    listing = [{"id": 4, "title": "Old School", "category": "Web", "points": 150,
                "description": "<p>View source.</p>", "num_solutions": 9}]
    scraper, _ = make_scraper(url="https://mell.example.test", routes={"/api/challenges.php": listing})
    assert scraper.detect_platform() == "mellivora"
    assert scraper.scrape() is True
    text = (tmp_path / "out" / "Web" / "Old School" / "challenge.txt").read_text(encoding="utf-8")
    assert "Points    : 150" in text and "Solves    : 9" in text and "View source." in text


def test_unknown_platform_returns_false_and_writes_nothing(make_scraper, tmp_path):
    scraper, site = make_scraper(url="https://plain.example.test")
    assert scraper.scrape() is False
    assert len(site.calls) == 4                      # one probe per platform, nothing else
    assert not (tmp_path / "out").exists()
