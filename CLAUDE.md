# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Status

This project has **no source code yet** — only Python virtual environments. There is no build, test, or lint setup. Update this file once code exists.

## Environment

Use `venv2`, not `venv`. `venv/` is a broken/abandoned environment (empty `Scripts/`, no `pyvenv.cfg`); `venv2/` is the working one (Python 3.14.2).

```powershell
.\venv2\Scripts\Activate.ps1
```

Or invoke directly without activating: `.\venv2\Scripts\python.exe script.py`

## Installed stack

Scraping is browser-driven, not HTTP-only:

- **selenium 4.48** + **undetected_chromedriver 3.5.5** — the driver stack. `undetected_chromedriver` is present specifically to get past bot detection, so new scrapers should use `undetected_chromedriver.Chrome()` rather than plain `selenium.webdriver.Chrome()`.
- **pandas 3.0** + **numpy** — for shaping/exporting scraped data.
- **requests 2.34** (with **PySocks** for SOCKS proxying) — for direct HTTP calls where a browser isn't needed.

There is no `requirements.txt`. If you add dependencies, generate one with `.\venv2\Scripts\pip.exe freeze > requirements.txt`.

## Notes

- Not a git repository. `venv2/.gitignore` self-ignores, but there is no top-level `.gitignore` — add one excluding `venv/` and `venv2/` if you run `git init`.
