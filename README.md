# Inboxbot

Reads a support inbox, decides what each email needs, and drafts replies **only where the answer is in the data**. Everything else goes to the right team with a one-line reason. Nothing is sent without a person approving it.

Built for the Kelvin Home Appliances sample inbox (24 emails, 13 service tickets; all data is invented).

![Inboxbot demo](docs/demo.gif)

▶ [Watch the screen recording on Google Drive](https://drive.google.com/file/d/1PSw_qFXZkH6mmAsw5Nv9SQFUNx1dr3yY/view?usp=sharing)

## Run it

Needs Python 3.10+. No packages to install.

```bash
python3 -m inboxbot        # triage the inbox → output/results.json and output/report.md
python3 -m unittest        # run the tests
```

Web UI (dashboard, inbox review, policy editor). Needs Node 20.19+ the first time, to build the UI:

```bash
make ui                    # builds the UI if needed, then serves http://127.0.0.1:8000
```

### Optional: Gemini

Without a key everything runs on rules and templates. With a key, Gemini classifies emails, summarises them for agents and writes the drafts; the safety rules still run first.

```bash
cp .env.example .env       # then paste a free key from https://aistudio.google.com/apikey
python3 -m inboxbot
```

`.env` is gitignored. A `GEMINI_API_KEY` already set in your shell takes priority over `.env`.

## What it did with the sample inbox

| Outcome | Emails | Count |
|---|---|---|
| Reply drafted for review | m05 m09 m10 m12 m14 m17 m19 m22 m24 | 9 |
| Routed to a team | m01–m04 m06–m08 m11 m13 m15 m18 m20 m21 m23 | 14 |
| Ignored (sales pitch) | m16 | 1 |

Rules mode and Gemini mode produce the same 24 decisions; Gemini changes the wording of drafts and adds summaries. The full table with reasons is in `output/report.md` after a run.

## How it decides

Each step can take an email *out* of automation. No step can put one back.

```mermaid
flowchart TD
    A[Email] --> B[Mask ID and phone numbers]
    B --> C{Policy keyword match?<br/>safety · fraud · legal · refund · cancel …}
    C -- yes --> R1[Route to that team, or ignore]
    C -- no --> D{Government ID in the email?}
    D -- yes --> R2[Route to support team]
    D -- no --> E[Classify intent<br/>rules, or Gemini if a key is set]
    E -- anything but a status question --> R3[Route by intent]
    E -- status question --> F{Ticket number}
    F -- wrong length, e.g. SR-4011 --> G1[Draft: please check the number]
    F -- not in the export --> R4[Route to support team]
    F -- found --> H{Ticket state}
    H -- closed · unassigned · visit is today · needs documents --> R5[Route to escalations, dispatch or service desk]
    H -- visit booked for a later day · waiting for a part --> G2[Draft from ticket facts]
    G2 --> V{Gemini draft has the right<br/>ticket, date and time?}
    V -- no --> T[Use the template instead]
    V -- yes --> Q[Agent approves, edits or rejects]
    G1 --> Q
    T --> Q
```

Decisions worth knowing:

- **Visits due today are never auto-answered.** The ticket export is a 7 am snapshot; only live dispatch knows if a technician is late (m01, m07, m15).
- **A wrong ticket number is never guessed.** SR-4011 is not matched to SR-40112, which belongs to another customer.
- **The model can only make things safer.** Policies run before Gemini; Gemini can route an email to a person but can't pull a flagged email back into automation.
- **Model drafts are checked against the facts.** A draft with the wrong ticket, day or time is replaced by the template.
- **The model only sees masked text.** ID and phone numbers are removed first.

## How it's built

```mermaid
flowchart LR
    subgraph local [Runs locally]
        CLI[python3 -m inboxbot] --> P[pipeline.py]
        UI[React UI] -- JSON API --> S[server.py] --> P
        P --> CFG[config/settings.json<br/>config/policies.json]
        P --> OUT[(output/<br/>results · report · reviews)]
    end
    P -. optional, masked text only .-> G[Gemini API]
```

```
inboxbot/
  pipeline.py      the decision steps above, one email at a time
  policies.py      load, validate and match routing rules
  classifier.py    RuleClassifier and GeminiClassifier (falls back to rules)
  responder.py     TemplateResponder and GeminiResponder (falls back to templates) + fact check
  gemini.py        REST client: JSON output, pacing, retries, cache, circuit breaker
  text.py          masking, ticket numbers, language
  storage.py       results.json, report.md, reviews.json
  server.py        JSON API and static UI
config/
  settings.json    use_model, model name, rate limit, paths, port
  policies.json    routing rules, editable in the UI
web/               React + Vite UI
tests/             10 tests
```

## Configuration

`config/settings.json`, no secrets:

| Key | Meaning |
|---|---|
| `use_model` | `true` to use Gemini when a key is present, `false` to always use rules |
| `model.name` | Gemini model, default `gemini-3.5-flash-lite` |
| `model.requests_per_minute` | Pacing to stay inside the free tier |
| `reply_signature` | Sign-off on drafts |

`config/policies.json` holds the routing rules. Each has keywords, an action (`route` or `ignore`) and a team. They are checked top to bottom; the first match wins. Edit them on the **Policies** page; a rule that fails validation is never saved.

Secrets live only in `.env` (see `.env.example`).

## Tests

`python3 -m unittest` runs 10 tests on the parts that would hurt most if wrong:

- all 24 sample emails get the expected decision (one table-driven test)
- ticket numbers in every format customers use; a short number is never matched to a real ticket
- ID and phone numbers never appear in any output
- a custom policy wins over the ticket lookup
- a model draft with the wrong date or an extra ticket is rejected

## Running it at 1,800 emails a week

- **Volume:** about 260 emails a day. Policies settle roughly a third without a model call, so about 1.1 Gemini calls per email, around 300 calls a day.
- **Cost:** about 760k input and 140k–300k output tokens a week (output includes the model's thinking tokens). At the paid rate for `gemini-3.5-flash-lite` ($0.30 per 1M input, $2.50 per 1M output) that is **roughly $1 a week**. The free tier covers testing; production should use a paid key for higher limits and data terms.
- **What it needs:** a connector to the real inbox or helpdesk (to read mail and create drafts and labels), a live ticket API instead of the daily export, and a scheduler or webhook. The pipeline is already one function per email, so these slot in around it.

## How the team reviews and trusts it

- Every decision shows **why**: the rule or ticket state that caused it.
- Drafts are **approved, edited or rejected** in the Inbox page; each decision is stored in `output/reviews.json`.
- Track the approval rate per type of email. A type moves to auto-send only after it is approved unchanged consistently.
- Policies can be changed by the team without a developer, and take effect on the next run.

## Note to the client

[docs/client-note.md](docs/client-note.md)
