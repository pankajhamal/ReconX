# ReconX

**Financial Reconciliation & Payment Failure Detection System**

ReconX compares a company's internal payment records with its payment provider's report. It finds discrepancies, separates failed payments from reporting errors, shows the money at risk, and lets you ask an AI assistant about the results.

![Dashboard](docs/screenshots/dashboard.png)

## 1. The problem

A digital wallet records every payment, and the payment gateway reports the same payments later. The two often disagree: different amounts or statuses, payments missing on one side, payments reported twice, or payments stuck in pending. Each one is money someone has to investigate. ReconX finds them automatically.

## 2. How it works

1. **Upload** the internal and provider CSV files. They are validated, and errors are shown line by line.
2. **Reconcile**: records are matched by `reference`, and amount, currency and status are compared.
3. **Save** each run as a batch, so past runs stay available for auditing.
4. **Review** the dashboard, filter the results, download a CSV report, or ask the assistant.

Each result gets one or more **categories**:

| Category | Meaning |
|---|---|
| `MATCHED` | Both systems agree |
| `PENDING` | Both agree the payment is not final yet |
| `AMOUNT_MISMATCH` / `STATUS_MISMATCH` / `CURRENCY_MISMATCH` | That field differs |
| `MISSING_PROVIDER` / `MISSING_INTERNAL` | Only one side has the payment |
| `DUPLICATE` | The provider reported the payment more than once |

It also gets a **payment outcome**, kept separate from the category: `SUCCESS`, `FAILED`, `PENDING`, or `NEEDS_INVESTIGATION` when the systems disagree. A payment can be `MATCHED` and still `FAILED`: the records agree, but the payment failed.

## 3. Architecture

```mermaid
flowchart LR
    U[User] --> D[React dashboard]
    D -->|REST| A[FastAPI backend]
    A --> I[Ingestion service]
    A --> R[Reconciliation engine]
    A --> S[Analytics service]
    A --> AI[Assistant service]
    I --> DB[(PostgreSQL)]
    R --> DB
    S --> DB
    AI -->|question + tool results| G[Google Gemini API]
    AI --> S
```

- The dashboard only talks to the API. All business logic is in `backend/app/services/`.
- The assistant never reads the database by itself. Gemini can only call three functions in `services/assistant.py` (`get_batch_summary`, `get_transaction`, `list_transactions`), which return real numbers from the selected batch.
- Everything runs in Docker: `db` (PostgreSQL 16), `backend` (FastAPI on port 8000) and `frontend` (React built and served by nginx on port 5173).

**Stack:** Python, FastAPI, PostgreSQL, SQLAlchemy, React (Vite), Recharts, Google Gemini, Pytest, Docker Compose.

## 4. Dataset

All data is **synthetic**, created by `backend/data/generator.py` for a fictional Nepal-based company. No ready-made datasets are used. Amounts are in paisa (`500000` = NPR 5,000).

The generator creates 1,000 internal transactions, copies each one as the provider record, and then changes the copies to create known problems:

| Scenario | Count | Scenario | Count |
|---|---:|---|---:|
| Matched (10% failed on both sides) | 500 | Duplicate | 30 |
| Amount mismatch | 200 | Currency mismatch | 30 |
| Missing provider record | 150 | Pending | 20 |
| Status mismatch | 50 | Amount + status mismatch | 20 |
| Missing internal record | 20 | | |

It also writes `ground_truth.csv`, which lists the expected category for every reference. A test checks that the engine gets all 1,020 references right.

## 5. Screenshots

| Transactions table | AI assistant |
|---|---|
| ![Transactions](docs/screenshots/transactions.png) | ![Assistant](docs/screenshots/assistant.png) |

## 6. Installation

Requires Docker.

```bash
git clone <repo-url> && cd ReconX
cp .env.example .env                                   # add GEMINI_API_KEY for the assistant (optional)
docker compose up -d --build
docker compose exec backend python data/generator.py   # creates the CSVs in backend/data/generated/
```

Open **http://localhost:5173**, choose the two generated CSV files, and click **Upload & run reconciliation**.

You can get a free Gemini key at [Google AI Studio](https://aistudio.google.com). Everything except the assistant works without one.

## 7. API

Interactive docs: http://localhost:8000/docs

| Method | Endpoint | Description |
|---|---|---|
| POST | `/uploads/internal`, `/uploads/provider` | Upload a CSV (replaces the old data) |
| POST | `/reconciliation/run` | Reconcile and create a batch |
| GET | `/reconciliation/batches` | List batches |
| GET | `/reconciliation/batches/{id}/results` | Results, filterable by `reference`, `category`, `payment_outcome`, `transaction_date` |
| GET | `/reconciliation/batches/{id}/summary` | Statistics and amount at risk |
| GET | `/reconciliation/batches/{id}/report` | CSV report |
| POST | `/assistant/ask` | Ask the assistant: `{"batch_id": 1, "question": "..."}` |

## 8. Testing

```bash
docker compose exec backend pytest
```

There are 25 tests. They cover CSV validation, every category and outcome, the amount-at-risk rules, the assistant's tools (with Gemini faked), and the ground-truth check. `python check_questions.py` asks the real assistant a set of questions.

## 9. Known limitations

- Matching uses only the exact `reference`, and amounts must match exactly. Fees and partial settlements are not handled.
- One provider. Currencies are compared, but not converted.
- There is no "pending too long" time limit.
- There is no authentication.
- The assistant does not remember earlier questions. It uses Gemini's rate-limited free tier, and the transaction details it looks up are sent to Google.
