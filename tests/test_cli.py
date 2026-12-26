"""Command line entry point, with the scraper itself stubbed out."""
import sys

import pytest

import ctf_scraper


def run_main(monkeypatch, argv, scrape_result=True, tty=False):
    created = []

    class Stub:
        def __init__(self, **kwargs):
            created.append(kwargs)

        def scrape(self):
            return scrape_result

    monkeypatch.setattr(ctf_scraper, "UniversalCTFScraper", Stub)
    monkeypatch.setattr(sys, "argv", ["ctf_scraper.py", *argv])
    monkeypatch.setattr(sys.stdin, "isatty", lambda: tty, raising=False)
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("prompted in a non-interactive run"))
    with pytest.raises(SystemExit) as exit_info:
        ctf_scraper.main()
    return exit_info.value.code, created


def test_options_reach_the_scraper(monkeypatch, tmp_path):
    code, created = run_main(monkeypatch, ["https://ctf.example.test", str(tmp_path), "-c", "session=x",
                                           "-t", "tok", "--dry-run", "--skip-existing", "--max-workers", "3",
                                           "--timeout", "9", "--rate-limit", "2"])
    assert code == 0
    assert created == [dict(url="https://ctf.example.test", cookies_str="session=x", output_dir=str(tmp_path),
                            skip_existing=True, dry_run=True, max_workers=3, timeout=9, verbose=False,
                            rate_limit=2.0, token="tok")]


def test_cookies_come_from_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("CTF_COOKIES", "session=from_env")
    _, created = run_main(monkeypatch, ["https://ctf.example.test", str(tmp_path)])
    assert created[0]["cookies_str"] == "session=from_env"


def test_no_cookies_and_no_terminal_does_not_prompt(monkeypatch, tmp_path):
    monkeypatch.delenv("CTF_COOKIES", raising=False)
    code, created = run_main(monkeypatch, ["https://ctf.example.test", str(tmp_path)])
    assert code == 0 and created[0]["cookies_str"] is None


def test_failed_scrape_exits_1_without_prompting(monkeypatch, tmp_path):
    code, _ = run_main(monkeypatch, ["https://ctf.example.test", str(tmp_path), "-c", "a=b"], scrape_result=False)
    assert code == 1


def test_no_url_prints_help_and_exits_1(monkeypatch, capsys):
    code, created = run_main(monkeypatch, [])
    assert code == 1 and created == [] and "usage:" in capsys.readouterr().out


def test_version_flag(monkeypatch, capsys):
    code, _ = run_main(monkeypatch, ["--version"])
    assert code == 0 and ctf_scraper.__version__ in capsys.readouterr().out
