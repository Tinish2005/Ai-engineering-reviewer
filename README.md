# AI Engineering Reviewer

An MCP-powered engineering review platform combining deterministic static code analysis, configurable engineering policies, and Gemini-assisted reasoning and refactoring.

The platform independently evaluates AI-generated code against security, complexity, maintainability and engineering standards before determining whether a candidate passes static validation.

**Submitted code is never executed. Static validation does not establish runtime correctness or behavioral equivalence.**

## Features

- **Static Code Analysis:** Python AST-based security, complexity and maintainability analysis.
- **Engineering Scoring:** Deterministic Rubric 3.0 scoring with weighted categories, severity deductions and score caps.
- **Company Policies:** Configurable YAML-based engineering rules.
- **AI-Assisted Review:** Gemini-generated explanations and actionable recommendations.
- **Intelligent Refactoring:** AI-generated candidates with independent static validation and feedback-based regeneration.
- **MCP Integration:** Reusable engineering tools exposed through the Model Context Protocol.
- **Multi-Language Support:** Python, Java, C and C++, with language-specific analysis coverage.
- **Interactive Workspace:** React dashboard with Monaco Editor, findings, code comparison and validation results.
- **Engineering Reports:** PDF, JSON and Markdown exports.
- **Observability:** Optional Langfuse tracing across Flask, MCP and Gemini, with token usage, latency and validation metadata.
- **Review History:** Browser-local analysis metadata and optional private SQLite history.


## Project Links

- [Live Application](https://ai-engineering-reviewer.vercel.app/)
- [Backend API Health](https://ai-engineering-reviewer.onrender.com/health)
- [GitHub Repository](https://github.com/Tinish2005/Ai-engineering-reviewer)

## Architecture

```mermaid
flowchart TD
    A[React Frontend / Monaco Editor] -->|REST API| B[Flask Backend / app.py]
    B --> P[MCP Client / mcp_client.py]
    X[Claude Desktop] --> Q[Built-in MCP Client]
    P -->|stdio| C[MCP Server / server.py]
    Q -->|stdio| C
    C --> D[Deterministic Analysis / core.py]
    D --> E[Security, Complexity, Maintainability, YAML Rules]
    E --> I[Rubric 3.0 Scoring]
    C --> J[AI Layer / Gemini]
    B --> L[Static Refactor Validation]
    L -->|Eligible failure| B
    B --> N[PDF / JSON / Markdown]
    B -.-> O[Langfuse]
    C -.-> O
    J -.-> O
    A -.-> H[Browser History]
```

The Flask backend manages HTTP requests and refactor assessment orchestration. Its MCP client invokes the server over stdio. Claude Desktop can independently launch the same server implementation in a separate process, without Flask or React. MCP provides a standardized tool interface; it does not improve the accuracy of the underlying analysis.

Engineering findings and scores are calculated deterministically. Gemini provides explanations and proposes refactoring candidates but does not determine engineering scores.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, Monaco Editor, Axios, Recharts |
| Backend | Python, Flask, Flask-CORS |
| Protocol | Model Context Protocol (MCP) |
| Static Analysis | Python AST, lexical analysis |
| Generative AI | Google Gemini |
| Engineering Policies | YAML, PyYAML |
| Observability | Langfuse |
| Storage | localStorage, SQLite |
| Reporting | ReportLab, JSON, Markdown |
| Testing | Python unittest, Node.js Test Runner |
| Deployment | Vercel, Render |

## Engineering Analysis

### Language Coverage

| Language | Analysis Method |
|---|---|
| Python | AST-based structural analysis |
| Java | Limited heuristic analysis |
| C | Limited heuristic analysis |
| C++ | Limited heuristic analysis |

Python receives the most comprehensive analysis. Unsupported checks in other languages are explicitly marked as `not_checked`.

### Security Analysis

The analyzer identifies selected security patterns, including:

- Potential hardcoded credentials and insecure credential fallbacks.
- Unsafe dynamic code execution.
- Unsafe command execution.
- Potential injection risks.
- Selected dangerous API usage.

### Complexity Analysis

- Cyclomatic complexity.
- Cognitive complexity.
- Function-level and scope-level metrics for Python.
- File-level estimates for Java, C and C++.

### Maintainability Analysis

- Missing documentation.
- Excessive function parameters.
- Potentially unused imports and parameters.
- Silent exception handling.
- Manual resource management.
- Structural maintainability issues.

## Engineering Scoring — Rubric 3.0

| Category | Default Weight |
|---|---:|
| Security | 35% |
| Complexity | 25% |
| Maintainability | 20% |
| Documentation | 10% |
| Company Rules | 10% |

The final engineering score is calculated using weighted category scores and applicable score caps.

| Condition | Maximum Score |
|---|---:|
| Critical security finding | 29 |
| One high-severity security finding | 59 |
| Multiple high-severity security findings | 49 |
| Limited non-Python analysis | 85 |

Additional caps may apply based on structural complexity, maintainability and policy violations. Unavailable categories may have their weights redistributed.

Scores represent project-defined engineering heuristics, not probabilities of correctness or security certifications.

## Configurable Company Rules

Engineering standards are defined in `rules.yaml`.

| Rule | Default Threshold |
|---|---|
| Maximum function length | 20 lines |
| Maximum cyclomatic complexity | 5 |
| Maximum cognitive complexity | 10 |
| Maximum parameters | 5 |
| Maximum line length | 120 characters |
| Forbidden calls | `eval`, `exec`, `os.system` |
| Minimum documentation coverage | 50% |

Each evaluated rule receives a pass or fail status. Unsupported rules are marked as not checked and are not counted as passed.

## AI Refactoring and Validation

The refactoring pipeline follows these stages:

1. Perform deterministic analysis of the original source.
2. Generate a refactoring candidate using Gemini.
3. Independently analyze the candidate using the same engineering rubric.
4. Evaluate configured static validation checks.
5. Attempt bounded feedback-based regeneration when eligible.
6. Return the candidate, score comparison and validation assessment.

Validation includes language consistency, scoring consistency, code changes, Python syntax, public callable signatures, security findings, score improvement and selected behavior-change indicators.

An increased engineering score does not automatically qualify a candidate as an acceptable improvement.

Candidates that fail validation are explicitly identified. Unchanged code is distinguished from failed validation.

## MCP Integration

The server exposes ten tools through MCP over stdio. Flask uses `mcp_client.py` to invoke engineering operations, while external clients can discover and invoke the same tools independently.

| Tool | Purpose | Gemini required for AI output |
|---|---|---|
| `detect_code_language` | Language detection | No |
| `get_metrics` | Source metrics | No |
| `get_complexity` | Complexity analysis | No |
| `get_security` | Security findings | No |
| `get_maintainability` | Maintainability findings | No |
| `check_company_rules` | Policy compliance | No |
| `get_engineering_score` | Deterministic scoring | No |
| `get_ai_reasoning` | Structured AI reasoning | Yes |
| `full_review` | Combined analysis and AI reasoning | Yes, for reasoning only |
| `generate_refactored_code` | Generate candidate source | Yes |

### Claude Desktop Setup

Complete the backend dependency and `.env` setup below. Add an entry under `mcpServers` in the configuration file used by your Claude Desktop installation, preserving existing entries and preferences. Example for Windows (replace the paths with your own absolute paths):

```json
{
  "mcpServers": {
    "ai-engineering-reviewer": {
      "command": "C:\\path\\to\\Ai-engineering-reviewer\\venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\Ai-engineering-reviewer\\server.py"],
      "env": {"PYTHONUNBUFFERED": "1"}
    }
  }
}
```

Restart Claude Desktop and confirm the server is running. Flask and React do not need to be running. Gemini-backed tools use the project's configured Gemini credentials, not Claude's credentials.

### External Client Verification

Nine of the ten tools were directly invoked through Claude Desktop. The standalone `get_ai_reasoning` tool was not independently invoked; AI reasoning was exercised through `full_review`.

- Security example: two high-severity findings, five of seven rules passed, and a final score of 49/100 after the security cap.
- Refactoring example: original score 89/100, candidate score 100/100, and documentation coverage improved from 0% to 100%. Candidate review used deterministic fallback when AI reasoning failed validation.
- A separate three-tool workflow verified live Langfuse telemetry for original review, candidate generation and candidate review.

The external client can generate and review candidates, but does not directly invoke the complete Flask refactor validation and regeneration workflow. A higher candidate score is not proof of behavioral equivalence.

## Installation

### Prerequisites

- Python
- Node.js and npm compatible with the project's Vite version
- Gemini API key for AI functionality
- Langfuse credentials, optionally

Clone the repository:

```bash
git clone -b final-recovered-build https://github.com/Tinish2005/Ai-engineering-reviewer.git
cd Ai-engineering-reviewer
```

### Backend Setup

Create a virtual environment:

```bash
python -m venv venv
```

Activate on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Activate on Linux or macOS:

```bash
source venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create a `.env` file using `.env.example` as the template.

Configure the required environment variables:

```dotenv
GEMINI_API_KEY=

LANGFUSE_SECRET_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com

ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
ENABLE_LOCAL_HISTORY=false
```

Langfuse configuration is optional. Never commit real credentials to the repository.

Start the backend:

```bash
python app.py
```

### Frontend Setup

Open a separate terminal:

```bash
cd frontend
npm ci
npm run dev
```

Local application addresses:

- Frontend: `http://localhost:5173`
- Backend: `http://127.0.0.1:5000`
- Health endpoint: `http://127.0.0.1:5000/health`

The frontend API address can be configured using `VITE_API_BASE_URL` in `frontend/.env.local`.

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Backend health check |
| POST | `/review` | Analyze submitted source code |
| POST | `/refactor` | Generate and assess a refactoring candidate |
| GET | `/history` | Optional private backend history |
| POST | `/export/pdf` | Generate PDF report |
| POST | `/export/json` | Generate JSON report |
| POST | `/export/markdown` | Generate Markdown report |

Example review request body:

```json
{
  "code": "def add(a, b):\n    return a + b"
}
```

## Testing and Evaluation

The project includes automated regression tests, curated evaluation fixtures and scoring-profile verification.

### Latest Local Verification

| Verification | Result |
|---|---|
| Python regression tests | 211/211 passed |
| Frontend regression tests | 21/21 passed |
| Curated evaluation benchmark | 37/37 passed |
| Scoring profiles | 12/12 passed |
| Frontend production build | Passed |
| npm dependency audit | 0 reported vulnerabilities at verification |

### Curated Evaluation Benchmark

| Category | Expected Cases Matched |
|---|---:|
| Security | 15/15 |
| Maintainability | 12/12 |
| Complexity | 10/10 |
| Total | 37/37 |

These are developer-authored regression fixtures designed to verify expected analyzer behavior. They do not represent independent real-world accuracy measurements.

### Run Backend Tests

From the repository root:

```bash
python -B run_tests.py
```

The dedicated runner disables live Langfuse telemetry during regression tests to avoid polluting operational traces.

### Run Evaluation

```bash
python -m evaluation.run_benchmark
python -m evaluation.run_quality_profiles
```

### Run Frontend Tests

```bash
cd frontend
npm ci
npm test
npm run build
```

### End-to-End Verification

Local and deployed application testing has covered:

- Engineering review.
- Successful static refactor assessment.
- Rejection of unsafe refactoring candidates.
- AI reasoning fallback.
- Original and candidate code comparison.
- Browser history.
- PDF, JSON and Markdown exports.

## Observability

Optional Langfuse instrumentation captures Flask request spans, MCP tool operations and Gemini generation attempts. Trace context is propagated across the Flask-to-MCP process boundary.

- Parent traces for web reviews and refactor workflows, with nested review, generation and static validation operations where applicable.
- Standalone MCP tool traces for independently invoked Claude Desktop operations.
- Requested model and provider-reported actual model, input/output/total tokens, provider-reported thinking tokens when available, estimated cost and latency.
- Attempt number, retry and fallback state, schema and grounding validation outcomes, and sanitized error metadata.
- Sanitized input/output summaries and counts rather than raw prompts, submitted source, generated code or credentials in generation telemetry.
- Isolated automated tests that disable live telemetry; observability failures do not block deterministic analysis.

Live local Flask and Claude Desktop workflows have been verified against Langfuse Cloud. In one external-client workflow, three successful Gemini generations recorded 3,822 total tokens, approximately $0.00264 estimated cost and 5.33 seconds of combined tool latency, with no retries or application-level model fallback. These are sample measurements, not performance guarantees or total Claude usage costs. Provider-reported model names may differ from requested names; both are recorded.

The upgraded telemetry must also be verified after deployment.

## Reports and Review History

Engineering reports include analysis findings, scoring information, company policies, source code and refactor validation results.

Supported formats:

- PDF for structured engineering reports.
- JSON for machine-readable analysis.
- Markdown for readable documentation.

Browser history stores up to 100 analysis metadata records, including scores, language, timestamps and assessment status.

Submitted source code and findings are not stored in browser history. Shared backend history is disabled by default.

## Project Structure

```text
AI-Engineering-Reviewer/
├── app.py
├── core.py
├── server.py
├── mcp_client.py
├── ai_layer.py
├── langfuse_client.py
├── trace_support.py
├── run_tests.py
├── rules.yaml
├── requirements.txt
├── .env.example
├── tools/
│   ├── security.py
│   ├── complexity.py
│   ├── maintainability.py
│   ├── rule_engine.py
│   ├── scorer.py
│   ├── refactor_validation.py
│   ├── refactor_retry.py
│   ├── exporter.py
│   └── pdf_exporter.py
├── evaluation/
├── tests/
└── frontend/
    ├── public/
    ├── src/
    ├── tests/
    ├── package.json
    └── vite.config.js
```

## Deployment

The application uses the following deployment targets (verify the deployed revision after each update):

- **Vercel:** React frontend.
- **Render:** Flask backend.
- **GitHub:** Source control.

Backend credentials are managed through environment variables. Verify health, review, refactoring, exports and live telemetry after redeployment. Use a production WSGI server for production hosting; `python app.py` is for local development. Frontend communication is configured using the backend API URL and allowed origins.

The Vite configuration includes an ESM alias for `decimal.js-light` to avoid a module-loading conflict between Monaco's AMD loader and Recharts.

## Limitations

- Static analysis cannot establish functional correctness or behavioral equivalence.
- Python analysis may miss dynamic, interprocedural and semantic vulnerabilities.
- Java, C and C++ analysis provides limited heuristic coverage.
- AI-generated explanations and refactoring candidates may be inaccurate or fail structured-output validation.
- Generated code requires human review before adoption.
- Developer-authored benchmarks are not independent accuracy measurements.
- Application-level rate limiting is not implemented. Visitors share the configured Gemini API quota.
- Review findings may be sent to Gemini, and refactoring sends submitted source code. Reports may also contain source code.
- This application is designed as an engineering portfolio demonstration rather than a hardened production service.

Do not submit real credentials, proprietary code or confidential information.

## Future Work

- Independent security benchmarking using externally authored code samples.
- Comparative evaluation against established static analysis tools.
- Additional LLM evaluation and guardrail testing.
- Broader external MCP client compatibility and evaluation.

## Author

**Tinish**

AI Engineering · Generative AI · Python Development

[GitHub](https://github.com/Tinish2005)
