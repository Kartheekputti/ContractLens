# ContractLens Frontend (Day 2)

React + TypeScript dashboard for ContractLens API compatibility and breaking-change detection. Connects to the Day 1 FastAPI backend.

## Stack

- React + TypeScript + Vite
- Tailwind CSS
- Axios
- React Router
- Lucide React
- Recharts

## Setup

```bash
cd frontend
npm install
cp .env.example .env
```

Ensure `VITE_API_BASE_URL` points at the running backend (default `http://localhost:8000`).

## Run

```bash
npm run dev
```

Open `http://localhost:5173`.

## Build

```bash
npm run build
```

## Backend prerequisites

1. Start PostgreSQL (`docker compose up -d` from the repo root).
2. Start the FastAPI backend:

```bash
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Pages

| Route | Purpose |
| --- | --- |
| `/` | Dashboard metrics and recent comparisons |
| `/specifications` | Upload, list, and delete OpenAPI specs |
| `/compare` | Compare two stored specifications |
| `/comparisons/:id` | Detailed report, filters, and risk charts |
| `/history` | Browse and reopen previous reports |
