# Receipts

**InnovateHER Hackathon 2026 - Track: Safety & Accessibility**

Receipts turns screenshots of online harassment into a dated, deduplicated evidence log and a report draft for the right recipient: a platform, a school or workplace, or the police.

**The app does not store your data.** It has no database and the app does not write screenshots to disk. On the hosted demo, the web server in front of the app may hold an upload in a temporary file while it is being passed on, and removes it when the request ends. Screenshots are sent through OpenRouter to an AI model provider to be read, and that provider's own data policy applies. The session lives in the browser tab and is gone when you close it.

> Receipts is not legal advice. Keep your original screenshots and, where possible, export the original conversation from the platform.

## Why

People being harassed online are told to "collect evidence", which means re-reading every message, writing down dates and usernames, and putting it all in order by hand. Receipts does the sorting, so the person only has to check it.

## How it works

1. **Upload** - tick the consent box and drop several screenshots. Exact duplicate images are skipped (SHA-256 in the browser).
2. **Read** - a vision model reads each screenshot and returns every message verbatim with sender, timestamp, a category (insult, threat, stalking, unwanted contact, none) and a severity from 1 to 5. It classifies by intent in context, so friendly banter is not flagged.
3. **Evidence log** - code (not AI) parses the timestamps, fills in dates within a screenshot, removes messages repeated across overlapping screenshots, sorts everything, and assigns log IDs (R-001, R-002, ...). You check each line against the original screenshot shown beside it and fix anything the model misread.
4. **Confirm who and when** - if the account you typed differs from the name on a screenshot, you decide whose messages they are; accounts are never merged on their own. Relative dates such as "Yesterday" need the day the screenshot was taken, or are printed as "Date not confirmed". The report is locked until this is done.
5. **Report** - choose the recipient. The model drafts the summary, pattern, and request in that recipient's style, citing log IDs. Code checks the draft for unknown IDs, mismatched quotes, wrong dates and wrong accounts, asks for one correction, and shows anything still wrong. The evidence table is built by code from your confirmed log. Save as PDF.
6. **Hide content** - one switch blurs message text and screenshots so you can organise the record without reading it again.

## Live demo

https://receipts.ssalhub.xyz - press **Try with samples** to open 10 invented screenshots with saved AI results. Please do not upload real evidence there. New screenshots and report drafts have a daily limit; past it, samples and manual entry still work and reports use a plain template.

## Run locally

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), Node 20+, an [OpenRouter](https://openrouter.ai) API key.

```bash
cd backend && cp .env.example .env   # put your OPENROUTER_API_KEY in .env
uv sync && uv run uvicorn app.main:app --host 127.0.0.1 --port 18761
```

In a second terminal:

```bash
cd frontend && cp .env.example .env && npm install && npm run dev   # http://127.0.0.1:18762
```

Tests: `cd backend && uv run pytest -q`. Demo data: `demo/screenshots/` (synthetic), expected results in `demo/truth.json`, generator in `demo/make_demo.py`, scorer in `demo/score.py`. The frontend can run without the backend using `VITE_MOCK=1`.

Or in one container, after `backend/.env` is filled in: `docker compose up -d --build`, then open http://127.0.0.1:18134.

## Built with

- Frontend: React, TypeScript, Vite. Print stylesheet for the PDF.
- Backend: Python, FastAPI, python-dateutil.
- AI: OpenRouter - `google/gemma-4-26b-a4b-it` (vision, default), falling back to `nvidia/nemotron-3.5-super-vl` and `meta/muse-ember-1.1:free`.
- `backend/vendor/llmclient`: the author's own OpenAI-compatible client (vision input, JSON parsing, retries), vendored so this repository runs on its own.

## Acknowledgements

- Built with AI coding assistants: Anthropic Claude Code for design, code, review and testing, and the Cursor agent (Grok model) for much of the code.
- Demo screenshots are synthetic, made for this project, and do not copy any real platform's interface. Names in them are invented.

## Build log (KST)

- Dec 12: model tests, first version of the backend and frontend
- Dec 13: account mismatch check, date handling, report checks, demo data
- Dec 14: sample mode, daily limits, deployment

The work was committed at the end, split by feature.
