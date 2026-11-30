# ReconX

**Financial Reconciliation & Payment Failure Detection System**

ReconX compares transactions from an internal payment system with the report from an external payment provider. It finds discrepancies, separates genuinely failed payments from reporting errors, shows how much money is at risk, and produces reconciliation reports. An AI assistant answers questions about the results in plain language.

![Dashboard](docs/screenshots/dashboard.png)

---

## 1. The problem

A digital wallet company processes payments through an external payment gateway. When a customer pays NPR 5,000:

1. The wallet records the transaction.
2. The gateway processes it.
3. The gateway later reports it in a transaction or settlement report.

These records don't always agree:

- The wallet says **SUCCESS**, but the provider says **FAILED**.
- The wallet records NPR 5,000, but the provider reports NPR 4,500.
- The provider processed a payment that the wallet has no record of.
- The same transaction appears twice in the provider report.
- A transaction stays **PENDING** for too long.

Each of these is a financial discrepancy that someone has to investigate. ReconX finds them automatically.

## 2. How it works

1. **Upload** the internal transactions CSV and the provider transactions CSV.
2. **Validate** the files: required columns, unique IDs, amounts, currencies, statuses and dates. Invalid files are rejected with line-by-line errors.
3. **Reconcile**: match records by `reference` and compare amount, currency and status.
4. **Detect** missing records, duplicates and mismatches, and work out each payment's real outcome.
5. **Save** the run as a batch, so every past run stays available for auditing.
6. **Report**: the dashboard shows statistics and the money at risk, the table can be filtered, and the results can be downloaded as CSV.
7. **Ask**: the AI assistant answers questions about the project and the selected batch.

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

## 4. Features

### Module 1: Transaction data management
- Upload the internal and provider CSV files from the dashboard.
- Each file is validated and stored in PostgreSQL. An upload **replaces** the previous data of that type, so a newly generated dataset takes effect immediately.
- Duplicate references are rejected in the internal file but allowed in the provider file, because a provider reporting a payment twice is exactly what we want to detect.

### Module 2: Reconciliation engine
Records are matched on `reference`. For each reference the engine:

1. Checks whether the reference appears more than once in the provider file.
2. Compares the amount, currency and status.
3. Flags references that exist on only one side.

| Category | Meaning |
|---|---|
| `MATCHED` | Both systems agree |
| `AMOUNT_MISMATCH` | Amounts differ |
| `STATUS_MISMATCH` | Statuses differ |
| `CURRENCY_MISMATCH` | Currencies differ |
| `MISSING_PROVIDER` | No provider record |
| `MISSING_INTERNAL` | No internal record |
| `DUPLICATE` | More than one provider record |
| `PENDING` | Both sides agree, but the payment is still pending |

A single result can carry **several flags**, for example `AMOUNT_MISMATCH;STATUS_MISMATCH`. A result is `MATCHED` only when it has no flags.

### Module 3: Payment failure detection
**Reconciliation status** and **payment outcome** are two separate things. A failed payment that both systems agree on is reconciled correctly, but it is still a failed payment.

| Reference | Internal | Provider | Reconciliation | Payment outcome |
|---|---|---|---|---|
| TXN-101 | SUCCESS | SUCCESS | MATCHED | SUCCESS |
| TXN-102 | SUCCESS | FAILED | STATUS_MISMATCH | NEEDS_INVESTIGATION |
| TXN-103 | FAILED | FAILED | MATCHED | FAILED |
| TXN-104 | PENDING | PENDING | PENDING | PENDING |
| TXN-105 | SUCCESS | — | MISSING_PROVIDER | NEEDS_INVESTIGATION |

**Amount at risk** shows the financial impact of each result:
- Only `AMOUNT_MISMATCH`: the difference between the two amounts.
- Any other discrepancy: the full transaction amount.
- `MATCHED` or `PENDING`: nothing.

### Module 4: Analytics dashboard
- **Summary cards**: internal transactions, provider transactions, matched, discrepancies, failed payments, pending payments, and total amount at risk.
- **Charts**: matched vs. unmatched, and payment outcomes.
- **Transaction table** with filters for reference, category, payment outcome and date.
- **Batch selector** to look at any earlier run.
- **CSV download** of the full reconciliation report.

![Transactions table filtered to amount mismatches](docs/screenshots/transactions.png)

### Module 5: AI assistant
A chat button at the bottom-right of the dashboard opens the assistant. It answers two kinds of questions:

- **About the project**: *"Tell me about ReconX"*, *"Why is ReconX useful?"*
- **About the selected batch**: *"How many transactions failed?"*, *"Why was TXN-1001 flagged?"*, *"Which discrepancy category has the highest financial impact?"*

It gets every number by calling the functions described in [Architecture](#3-architecture), so it does not make up figures. Questions about anything else are refused with *"I can only answer questions about ReconX."* It uses Google Gemini (`gemini-3.5-flash-lite` by default) with a free API key.

![AI assistant](docs/screenshots/assistant.png)

## 5. Technology stack

| Technology | Role |
|---|---|
| Python 3.12 | Application logic |
| FastAPI | REST API |
| PostgreSQL 16 | Data storage |
| SQLAlchemy 2.0 | Database access |
| pydantic-settings | Configuration from `.env` |
| React (Vite) | Dashboard |
| Recharts | Charts |
| Google Gemini (`google-genai`) | AI assistant |
| Pytest | Tests |
| Docker Compose | Runs the database, backend and frontend |

## 6. Dataset

Every record in this project is **fictional**. It is generated by our own script (`backend/data/generator.py`) for a made-up Nepal-based payment company. No ready-made datasets are used.

The generator:

1. Creates 1,000 internal transactions over six days from 20 Nov 2026, with random amounts, payment methods and times.
2. Copies each one as the provider's record, then changes the copy according to its scenario: a different amount, a different status, another currency, removed, or reported twice.
3. Adds provider records that have no internal record.
4. Marks 10% of the matched payments as `FAILED` on both sides: correctly reconciled, but failed payments.
5. Exports `internal_transactions.csv`, `provider_transactions.csv` and `ground_truth.csv` to `backend/data/generated/`.

It uses a fixed random seed, so every run creates exactly the same files.

| Scenario | Transactions | Internal rows | Provider rows |
|---|---:|---:|---:|
| Matched | 500 | 500 | 500 |
| Amount mismatch | 200 | 200 | 200 |
| Missing provider record | 150 | 150 | 0 |
| Status mismatch | 50 | 50 | 50 |
| Duplicate provider record | 30 | 30 | 60 |
| Currency mismatch (edge case) | 30 | 30 | 30 |
| Pending | 20 | 20 | 20 |
| Amount **and** status mismatch (edge case) | 20 | 20 | 20 |
| Missing internal record | 20 | 0 | 20 |
| **Total** | **1,020** | **1,000** | **900** |

These numbers are testing assumptions, not real-world statistics. They can be changed in `SCENARIOS` and `MISSING_INTERNAL_COUNT` at the top of the generator.

### Ground truth
Because we create every discrepancy ourselves, we know the right answer for every reference. `ground_truth.csv` records it:

```csv
reference,expected
TXN-1001,MISSING_PROVIDER
TXN-1002,AMOUNT_MISMATCH
```

A test runs the reconciliation engine on the generated files and checks that its category for **every** reference equals the expected one. This proves the engine is correct on all 1,020 references, not just on a few hand-written examples.

### CSV format

Amounts are integers in **paisa** (`500000` = NPR 5,000.00), which avoids floating-point rounding errors.

`internal_transactions.csv`
```csv
transaction_id,reference,amount,currency,status,payment_method,created_at
INT-1001,TXN-1001,500000,NPR,SUCCESS,WALLET,2026-11-25 10:30:00
```

`provider_transactions.csv`
```csv
provider_id,reference,amount,currency,status,processed_at
PRV-2001,TXN-1001,500000,NPR,SUCCESS,2026-11-25 10:30:05
```

Allowed statuses: `SUCCESS`, `FAILED`, `PENDING`.

## 7. Database design

| Table | Purpose |
|---|---|
| `internal_transactions` | The uploaded internal records |
| `provider_transactions` | The uploaded provider records |
| `reconciliation_batches` | One row per reconciliation run, with the record counts |
| `reconciliation_results` | One row per reference per batch, with its categories and payment outcome |

Each result stores the IDs of the records it compared **and a copy of the values it compared** (amounts, currencies, statuses). Old batches are never deleted, so a past run can still be explained after new files have been uploaded. This keeps a full audit history.

## 8. Project structure

```
ReconX/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app
│   │   ├── core/              # settings (config.py) and database connection
│   │   ├── models/            # SQLAlchemy tables
│   │   ├── schemas/           # API response models
│   │   ├── routes/            # uploads, reconciliation, assistant endpoints
│   │   └── services/          # ingestion, reconciliation, analytics, assistant
│   ├── data/
│   │   ├── generator.py       # synthetic dataset generator
│   │   └── generated/         # generated CSV files (not in git)
│   ├── tests/
│   ├── check_questions.py     # asks the assistant a fixed list of questions
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                  # React dashboard (Vite)
│   ├── src/
│   │   ├── App.jsx
│   │   ├── api.js             # calls to the backend
│   │   ├── format.js          # NPR formatting, category lists
│   │   └── components/        # upload, summary cards, charts, table, assistant
│   └── Dockerfile             # builds the app and serves it with nginx
├── docs/screenshots/
├── docker-compose.yml
├── .env.example
└── README.md
```

## 9. Installation

Requires **Docker** (Docker Desktop on Mac or Windows).

```bash
git clone <repo-url> && cd ReconX

# 1. Settings: copy the example and add your Gemini key (optional, only for the assistant)
cp .env.example .env

# 2. Build and start the database, backend and frontend
docker compose up -d --build

# 3. Generate the synthetic CSV files (written to backend/data/generated/)
docker compose exec backend python data/generator.py
```

Then:

1. Open the dashboard at **http://localhost:5173**.
2. Choose `backend/data/generated/internal_transactions.csv` and `provider_transactions.csv`.
3. Click **Upload & run reconciliation**.

The API runs at http://localhost:8000, with interactive docs at http://localhost:8000/docs.

**AI assistant key:** get a free key from [Google AI Studio](https://aistudio.google.com) ("Get API key") and set `GEMINI_API_KEY=` in `.env`. After changing `.env`, run `docker compose up -d backend`. Everything except the assistant works without a key.

To stop: `docker compose down`. Add `-v` to also delete the database.

## 10. API

| Method | Endpoint | Description |
|---|---|---|
| POST | `/uploads/internal` | Upload the internal CSV (form field `file`). Replaces the previous internal data |
| POST | `/uploads/provider` | Upload the provider CSV (form field `file`). Replaces the previous provider data |
| POST | `/reconciliation/run` | Reconcile the uploaded data and save it as a new batch. Returns its summary |
| GET | `/reconciliation/batches` | List all batches, newest first |
| GET | `/reconciliation/batches/{id}/results` | Results of a batch. Optional filters: `reference`, `category`, `payment_outcome`, `transaction_date` |
| GET | `/reconciliation/batches/{id}/summary` | Counts, amount at risk, and totals by category, payment outcome and date |
| GET | `/reconciliation/batches/{id}/report` | Download the batch results as CSV |
| POST | `/assistant/ask` | Ask the assistant. Body: `{"batch_id": 1, "question": "How many transactions failed?"}` |

An invalid CSV returns `400` with a list of errors, for example:

```json
{"detail": {"errors": ["Line 2: amount '50.5' must be a positive whole number of paisa"]}}
```

## 11. Testing

```bash
docker compose exec backend pytest
```

The 25 tests cover:

| File | What it checks |
|---|---|
| `test_reconciliation.py` | Every category and payment outcome, multiple flags, and the **ground-truth test**: the engine's result for all 1,020 generated references equals `ground_truth.csv` |
| `test_ingestion.py` | CSV validation (missing columns, empty values, invalid amounts, currencies, statuses and dates, duplicates) and that the generated files are valid |
| `test_analytics.py` | Amount at risk and the batch summary |
| `test_assistant.py` | The text given to the model, and that the assistant's tools return real data. Gemini is replaced by a fake, so no key or internet is needed |

To try the real assistant (needs `GEMINI_API_KEY` and at least one batch):

```bash
docker compose exec backend python check_questions.py
```

It asks project questions, data questions and two off-topic questions, and prints the answers.

## 12. Known limitations

- Records are matched only on an exact `reference`. There is no fuzzy matching.
- Amounts must match exactly. There is no tolerance for fees or partial settlements.
- One provider is modelled. A currency mismatch is detected, but amounts in different currencies are not converted.
- An upload replaces the previous data of that type; it does not merge files.
- `PENDING` means a transaction hasn't been finalised. There is no time-based "pending too long" threshold.
- There is no authentication. CORS only lets the dashboard's address call the API from a browser.
- The assistant answers each question on its own; it does not remember earlier questions in the chat.
- The assistant uses Gemini's free tier, which is rate-limited. The question and the tool results (transaction details) are sent to Google.
- The dataset is synthetic, so real provider reports may have formats it doesn't cover.
