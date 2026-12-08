# ContractLens Backend (Day 1 – Core Analysis Engine)

ContractLens is a deterministic API Change Impact & Intelligence Platform that parses OpenAPI 3.x specifications (JSON/YAML), detects structural diffs, classifies backward compatibility (`BREAKING`, `NON_BREAKING`, `UNKNOWN`), assigns transparent rule-based risk scores, and persists comparison reports in PostgreSQL.

## Project Structure

```text
contractlens/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (/api/health, /api/specifications, /api/analyses)
│   │   ├── core/           # Configuration, logging, centralized exception handlers
│   │   ├── database/       # SQLAlchemy 2.0 Base, engine, session lifecycle
│   │   ├── models/         # ORM models (Specification, Comparison, Change)
│   │   ├── schemas/        # Pydantic v2 request/response models
│   │   ├── services/       # Parser, SpecManager, DiffEngine, CompatibilityAnalyzer, RiskEngine, AnalysisService
│   │   ├── utils/          # Filename sanitization & path normalization helpers
│   │   └── main.py         # FastAPI app factory & lifespan
│   ├── sample_specs/       # Sample OpenAPI 3.x JSON/YAML fixtures
│   ├── tests/              # Pytest unit & PostgreSQL integration tests
│   ├── .env.example
│   ├── requirements.txt
│   └── README.md
├── docker-compose.yml
└── .gitignore
```

## Setup

1. Create a virtual environment and install dependencies:
   ```bash
   cd backend
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS:
   # source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   Update `DATABASE_URL` and `TEST_DATABASE_URL` in `backend/.env` if not using the bundled `docker-compose.yml` defaults.

3. Start PostgreSQL (optional via Docker Compose from repo root):
   ```bash
   docker compose up -d
   ```
   Create the separate test database if running Pytest integration tests:
   ```bash
   docker exec -it contractlens-postgres psql -U contractlens -d contractlens -c "CREATE DATABASE contractlens_test;"
   ```

## Running the Application

```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive OpenAPI docs are available at `http://localhost:8000/docs`.

## Running Tests

```bash
cd backend
pytest -v
```

Unit tests (`test_parser.py`, `test_diff_engine.py`, `test_compatibility.py`, `test_risk_engine.py`) run without a database. API integration tests (`test_api.py`) run against `TEST_DATABASE_URL` (PostgreSQL).

## API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service and PostgreSQL health check |
| `POST` | `/api/specifications/upload` | Upload & validate OpenAPI 3.x JSON/YAML spec |
| `GET` | `/api/specifications` | List stored specifications |
| `GET` | `/api/specifications/{spec_id}` | Retrieve specification metadata and content |
| `DELETE` | `/api/specifications/{spec_id}` | Delete specification and cascaded comparisons |
| `POST` | `/api/analyses/compare` | Compare two specifications (`old_spec_id`, `new_spec_id`) |
| `GET` | `/api/analyses` | List stored comparison summaries |
| `GET` | `/api/analyses/{analysis_id}` | Retrieve detailed comparison report |
| `GET` | `/api/analyses/{analysis_id}/changes` | Retrieve detected changes (optional `compatibility_status` filter) |
| `GET` | `/api/analyses/{analysis_id}/compatibility` | Retrieve compatibility analysis summary and changes |
| `GET` | `/api/analyses/{analysis_id}/risk` | Retrieve overall risk report and severity distribution |

## Compatibility & Risk Rules

- **Backward Compatibility Direction**: Existing consumers send requests and expect responses matching the old specification.
  - **Breaking**: Removed endpoints/operations/response fields/response status codes/request parameters; incompatible response or request type changes; newly required request parameters, bodies, or properties; response properties downgraded from required to optional; introducing mandatory authentication where none was required or breaking existing security schemes.
  - **Non-Breaking**: Added endpoints/operations/response status codes; added optional request parameters/properties; added response properties; relaxed request requirements; compatible type widening on requests (`integer -> number`) or narrowing on responses (`number -> integer`); adding alternative auth methods without dropping existing ones.
  - **Review Required (`REVIEW_REQUIRED`)**: Path parameter renames (HTTP-wire compatible, SDK binding may break), standalone component schema removals/modifications, removed authentication requirements, `oneOf`/`anyOf` compositions, and unresolved `$ref`s.
- **Risk Scoring (0–100)**:
  - `0–29`: `LOW`, `30–59`: `MEDIUM`, `60–84`: `HIGH`, `85–100`: `CRITICAL`.
  - All rule weights and aggregation coefficients are configurable via `RiskWeightsConfig` / `RISK_WEIGHT_*` environment variables.
  - **Comparison Aggregation (`severity_count_anchored`)**: Anchored at the highest individual change severity score, plus configurable bounded bonuses for additional breaking changes, review-required changes, and non-breaking volume, capped at `100` (or `29` when zero breaking/review-required changes exist). Scores are deterministic severity weights, not statistical probabilities.
