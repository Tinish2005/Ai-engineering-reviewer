# AI Engineering Reviewer

An MCP-powered code review workspace combining deterministic static analysis, configurable engineering policies, and Gemini-assisted reasoning and refactoring. The application independently evaluates generated candidates rather than treating LLM output as verified code.

**Static analysis only — not a runtime verifier.** Submitted code is never executed.

## Demo

- [Frontend](https://ai-engineering-reviewer.vercel.app)
- [Backend health endpoint](https://ai-engineering-reviewer.onrender.com/health)

These are the existing deployment addresses; the latest local release may not yet be deployed.

## Features

- Python AST-based security and maintainability checks, including credential defaults, unsafe calls, selected injection patterns, unused names, and resource management.
- Cyclomatic and cognitive complexity estimates with Python scope-level results.
- Configurable YAML engineering policies with pass, fail and not-checked statuses.
- Deterministic engineering score (Rubric 3.0), severity deductions and score caps.
- Gemini-generated review summaries and refactoring candidates, validated structured responses, provider fallback and deterministic review fallback.
- Static candidate assessment and one validation-feedback regeneration when eligible; unchanged clean code has a distinct no-change status.
- Java, C and C++ heuristic analysis with explicit coverage limitations.
- React workspace, Monaco editor and component-based rendering of structured review results.
- JSON, Markdown and compact PDF reports; browser-local analysis history, optional private SQLite history and Langfuse observability integration.

## Architecture

```mermaid
flowchart TD
    A[React / Monaco] -->|HTTP| B[Flask API]
    B -->|MCP client / stdio| C[MCP server]
    C --> D[Deterministic analysis pipeline]
    D --> E[Security / maintainability / complexity / metrics]
    D --> F[YAML rule engine]
    E --> G[Rubric 3.0 scoring]
    F --> G
    G --> H[Gemini review reasoning]
    C --> I[Gemini refactor candidate]
    I --> B
    B --> J[Static candidate validation and bounded feedback retry]
    J --> C
    B --> K[PDF / JSON / Markdown exports]
    D -.-> L[Optional Langfuse telemetry]
    D -.-> M[Private local SQLite history]
    A -.-> N[Browser-local metadata history]
```

MCP exposes reusable analysis and refactoring capabilities across a stdio transport. Flask handles the HTTP interface and refactor assessment orchestration; the deterministic engine computes findings and scores, while Gemini explains findings and proposes changes. Generated code is not automatically applied or executed.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Monaco Editor, Axios, Recharts |
| Backend | Python, Flask, Flask-CORS |
| Protocol | Model Context Protocol (MCP), stdio |
| Analysis | Python AST, lexical heuristics for Java/C/C++ |
| AI | Google Gemini (primary `gemini-2.5-flash`) |
| Policy | YAML / PyYAML |
| Observability | Langfuse |
| Storage | Browser localStorage (metadata only); SQLite (optional private backend history) |
| Reporting | ReportLab, JSON, Markdown |

## Engineering scoring

| Category | Default weight |
|---|---:|
| Security | 35% |
| Complexity | 25% |
| Maintainability | 20% |
| Documentation | 10% |
| Company rules | 10% |

Unavailable categories are handled separately and weights may be redistributed. The final score is constrained by applicable severity, complexity, maintainability and coverage caps. Critical security findings cap the score at 29, one high finding at 59, multiple high findings at 49, and limited non-Python analysis at 85. These are project-defined heuristic policies, not an industry certification or probability of correctness. Scores from different rubric versions are not directly comparable.

### Configurable policy (`rules.yaml`)

| Active rule | Default |
|---|---|
| Maximum function length | 20 lines |
| Maximum cyclomatic complexity | 5 |
| Maximum cognitive complexity | 10 |
| Maximum parameters | 5 |
| Maximum line length | 120 characters |
| Forbidden calls | `eval`, `exec`, `os.system` |
| Minimum documentation coverage | 50% |

Unsupported checks are marked `not_checked`, not passed. The rule score covers evaluated rules only.

## Refactoring workflow

1. Analyze the original source and generate a candidate using Gemini.
2. Reanalyze the candidate using the same scoring rubric.
3. Check language, code changes, Python syntax and public signatures where supported, serious security findings, score improvement and selected behavior-change indicators.
4. If eligible, attempt one regeneration using failed-check feedback. Retain a visibly failed assessment if the replacement fails.
5. Review the candidate manually and export the result. Static checks cannot establish semantic equivalence.

## Run locally (Windows PowerShell)

From the repository root, using a compatible Python installation and Node.js version supported by the project's Vite release:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Skip environment creation and copying if you already have a working `venv` and `.env`. Never overwrite real credentials. Configure `.env` privately:

```dotenv
GEMINI_API_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,https://ai-engineering-reviewer.vercel.app
ENABLE_LOCAL_HISTORY=false
```

Gemini credentials enable AI features; deterministic review can remain available when AI reasoning fails. Langfuse credentials are optional.

**Terminal 1 (backend):**

```powershell
.\venv\Scripts\Activate.ps1
python app.py
```

**Terminal 2 (frontend):**

```powershell
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Backend health: `http://localhost:5000/health`. To override the API address, set `VITE_API_BASE_URL` in `frontend/.env.local` before starting or building the frontend. `python app.py` uses Flask's development server for local testing.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Service health |
| POST | `/review` | Review source (`{"code":"..."}`) |
| POST | `/refactor` | Generate and assess candidate (`{"code":"..."}`) |
| GET | `/history` | Optional local review history |
| POST | `/export/<format>` | Export current report payload (`pdf`, `json`, `markdown`) |

## Tests and evaluation

Latest local regression results: **190 Python tests and 7 JavaScript tests passed** (separate runs); frontend production build passed before the PDF-only patch. The browser-history patch adds eight passing Node tests (15 JavaScript tests total in the patch environment); verify the updated production build locally.

| Curated benchmark | Exact cases matched |
|---|---:|
| Security | 15/15 |
| Maintainability | 12/12 |
| Complexity | 10/10 |
| Total | 37/37 |
| Developer-defined scoring profiles | 12/12 |

These are developer-authored regression fixtures, not independent real-world accuracy estimates. Live testing included clean, moderate and critically vulnerable Python snippets (scores 100, 79 and 24), plus Java, C and C++ samples. A previously 17-page example was redesigned into a five-page PDF; longer reports may paginate further.

```powershell
python -m unittest discover -s tests -v
python -m evaluation.run_benchmark
python -m evaluation.run_quality_profiles
cd frontend
node --test tests/viewModel.test.js
npm run build
```

## Project structure

```text
app.py                 Flask endpoints and assessment orchestration
core.py                Deterministic review pipeline
server.py              MCP server tools
mcp_client.py          MCP client transport
ai_layer.py            Gemini integration and fallback
langfuse_client.py     Optional telemetry
rules.yaml             Configurable engineering policy
tools/                 Analysis, scoring, validation, history and exports
evaluation/            Curated benchmark and scoring profiles
tests/                 Python regression tests
frontend/              React/Vite workspace and JavaScript tests
data/                  Local database (not for publication)
```

## Limitations and privacy

- Python analysis is static and heuristic; dynamic dispatch, interprocedural data flow and semantic bugs may escape detection.
- Java/C/C++ use file-level lexical estimates; compiler validation and public interface verification are not implemented for these languages.
- A high score or successful static assessment is not evidence of functional correctness, security or behavior preservation.
- AI reasoning may be unavailable or rejected by structured-output validation. Refactoring can change error handling or other behavior and requires human review.
- Review findings may be sent to Gemini; refactoring sends source code. Reports include source code. Do not submit real secrets or confidential code.
- The frontend stores up to 100 analysis metadata records in browser localStorage: scores, dates, language, rubric, analysis type and refactor assessment status. No submitted code, findings or credentials are stored in browser history. Clear history removes only this application’s history key. History is specific to the browser profile and origin; people sharing that profile can see it. Shared server history is disabled by default. Optional private SQLite history remains available through the backend API; older databases are not automatically deleted.
- No application-level rate limiting is implemented; public users share the configured Gemini quota. This is a portfolio demonstration, not a hardened production service.
- Langfuse integration is covered by mocked tests; live telemetry should be verified with the configured account.

## Deployment

Existing deployment targets: Render (backend) and Vercel (frontend). Configure secrets only on the backend, set the allowed frontend origin, keep shared history disabled, and configure `VITE_API_BASE_URL` for the frontend if necessary. Verify health, review, refactoring and downloads after deploying. Use a production WSGI server for a production deployment rather than Flask's development server.

## Author

Tinish
