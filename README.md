# ctf_scapper

[![tests](https://github.com/Shoaib-Bin-Rashid/ctf_scapper/actions/workflows/test.yml/badge.svg)](https://github.com/Shoaib-Bin-Rashid/ctf_scapper/actions/workflows/test.yml)

A command line tool that saves the challenges of a CTF you are registered for to disk:
one folder per category, one folder per challenge, with the description as text and the
attached files next to it. It talks to the platform's JSON API with your own session
cookie or token, so it can only read what your account can already see.

## What it does

- Detects the platform by probing its API: CTFd (`/api/v1/challenges`), rCTF (`/api/v1/challs`),
  picoCTF (`/api/challenges/`), and a Mellivora-style endpoint (`/api/challenges.php`).
- For each challenge writes `challenge.txt` (name, category, points, solves, tags, description
  with HTML stripped, file URLs; hints for picoCTF) and downloads the attached files.
- Writes `index.json` with all challenge metadata and `.scraper_state.json` so a later run
  with `--skip-existing` skips what is already complete.
- Downloads in a thread pool (`--max-workers`, default 5), retries a failed request up to
  3 times, and treats a file shorter than its `Content-Length` as failed.
- `--rate-limit N` caps challenge-detail and file requests at N per second.
- `--dry-run` lists the first challenges without writing anything.
- `--browser` (optional, needs Playwright) opens Chromium, lets you log in by hand, then
  retries the API with the browser's cookies; if that fails it saves only the challenge
  names and categories it can read from the page.
- Cookies are bound to the CTF's host and the Bearer token is dropped for files hosted
  elsewhere, so credentials are not sent to a CDN or to a link found in a description.

## Use it within the rules

Run it only against events you take part in, with your own account, and only when the
event's rules and the site's terms allow automated access. Many CTFs forbid automated
requests against the scoreboard platform; ask the organisers if unsure. Set `--rate-limit`
and a low `--max-workers` on shared or small infrastructure. The tool does not solve
CAPTCHAs, does not log in for you, and does not get past access controls: without a valid
session it gets nothing. Challenge content belongs to its authors; do not republish it
without permission. Treat your cookie and token as passwords: prefer the `CTF_COOKIES`
environment variable or `-c @file` over typing them on the command line.

## Install

Python 3.11 or newer.

```bash
git clone https://github.com/Shoaib-Bin-Rashid/ctf_scapper.git
cd ctf_scapper
pip install -r requirements.txt

# optional, only for --browser
pip install playwright && playwright install chromium
```

## Usage

```bash
# CTFd, cookie from the environment
export CTF_COOKIES="session=..."
python3 ctf_scraper.py "https://ctf.example.org/challenges" ./out

# cookie from a file
python3 ctf_scraper.py "https://ctf.example.org/challenges" -c @cookies.txt ./out

# rCTF, Bearer token
python3 ctf_scraper.py "https://ctf.example.org" -t "$RCTF_TOKEN" ./out

# preview, resume, slow down
python3 ctf_scraper.py "https://ctf.example.org/challenges" --dry-run ./out
python3 ctf_scraper.py "https://ctf.example.org/challenges" --skip-existing ./out
python3 ctf_scraper.py "https://ctf.example.org/challenges" --rate-limit 2 --max-workers 2 ./out

# manual login in a browser
python3 ctf_scraper.py --browser "https://ctf.example.org" ./out
```

| Option | Meaning |
|---|---|
| `url` | Any URL on the CTF site; only scheme and host are used |
| `output_dir` | Output folder, default `./output` |
| `-c, --cookies` | Cookie header string (`a=b; c=d`) or `@file` |
| `-t, --token` | Bearer token (rCTF) |
| `--browser` | Manual-login browser mode |
| `--dry-run` | List challenges, write nothing |
| `--skip-existing` | Skip challenges and files already saved |
| `--max-workers N` | Parallel downloads, default 5 |
| `--timeout N` | Request timeout in seconds, default 30 |
| `--rate-limit N` | Requests per second, default unlimited |
| `-v, --verbose` | Debug logging |
| `--version` | Print version |

Exit status is 0 when the listing was scraped (individual challenges may still have failed;
see the summary and `failed_challenges` in the state file) and 1 otherwise.

## Output

```
out/
├── .scraper_state.json
├── index.json
├── Web/
│   └── Baby SQLi/
│       ├── challenge.txt
│       └── app.zip
└── Crypto/
    └── RSA_ Warmup/
        └── challenge.txt
```

Characters that are unsafe in file names (`< > : " / \ | ? *`) become `_`.
picoCTF files go into a `files/` subfolder.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The suite is offline: `tests/conftest.py` makes any attempt to open a connection fail the
test, and every response comes from the synthetic JSON and HTML files in `tests/fixtures/`.
It covers:

- full scrapes of the CTFd, rCTF, picoCTF and Mellivora-style fixtures, checking the written
  `challenge.txt`, downloaded bytes, `index.json`, state file and counters
- platform detection, including an rCTF `badToken` reply, a login page returned instead of
  JSON, and an unknown site
- pagination, HTML-to-text conversion, hint and file-link extraction
- downloads: retry, giving up, HTTP errors, truncated files, file name sanitising, `--skip-existing`
- credential scoping: cookies and token are not prepared for other hosts
- cookie parsing, the state file round trip, the rate limiter
- the browser-mode page parsers on a saved HTML page, through a BeautifulSoup stand-in for
  the Playwright page object
- the command line: option handling, environment cookies, non-interactive runs

CI runs the suite on Python 3.11, 3.12 and 3.13 on every push and pull request.

## Limits

- The tests use hand-written fixtures in the shape of each platform's API. No live event is
  contacted by the tests, and platforms change between versions, so a real site may answer
  differently. The Mellivora-style endpoint in particular has not been checked against a
  real Mellivora installation.
- Anything the platform hides from your account (locked or unreleased challenges) is not saved.
  CTFd hints, dynamic instances, and connection info outside the description are not saved.
- For picoCTF every link in a challenge description is treated as a file to download.
- Two challenges with the same name in the same category overwrite each other.
- `--skip-existing` trusts a file that already exists, including one cut short by an
  interrupted run. Delete it to fetch it again.
- The listing request and the picoCTF detail requests are not covered by `--rate-limit`.
- Browser mode needs a terminal and a display. Its page parsers rely on common CSS class
  names and return names and categories only, never descriptions or files. The Playwright
  launch itself is not tested.
- Sites behind an interactive bot check work only if your own browser session's cookies are
  still valid; the tool does nothing about such checks itself.
- Requests are sent with a desktop Chrome User-Agent string rather than one naming this tool.
- Cookies for a single-label host such as `localhost` cannot be bound to that host and are
  sent with every request the session makes.

## License

MIT, see [LICENSE](LICENSE). Author: Shoaib Bin Rashid.
