# Contributing

## Setup

```bash
git clone https://github.com/Shoaib-Bin-Rashid/ctf_scapper.git
cd ctf_scapper
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Tests

```bash
python -m pytest
```

The suite never opens a connection: `tests/conftest.py` fails any test that tries to, and
all platform responses come from the synthetic files in `tests/fixtures/`. Keep it that way.
Do not commit real cookies, tokens, or content downloaded from a real event.

## Adding a platform

1. Add a probe in `UniversalCTFScraper.detect_platform()`
2. Add a `scrape_<platform>()` method and wire it into `scrape()`
3. Add a fixture with the response shape and a test that runs a full scrape against it

## Bugs

Open an issue with the command you ran (cookies and tokens removed) and the output of `-v`.
