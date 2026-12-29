# ReconIQ

Financial Transaction Reconciliation and Exception
Detection Engine built using Python and SQL.

## Overview

ReconIQ automates the comparison of internal financial
ledgers and bank statements. It detects transaction
discrepancies, identifies possible reference mismatches,
generates SQL-based analytics, and exports structured
Excel reports.

## Key Features

- Automated transaction reconciliation
- Missing transaction and duplicate reference detection
- Amount and date mismatch detection
- Explainable candidate matching with similarity scoring
- Ambiguous match detection and manual review flags
- SQLite persistence and reconciliation run history
- SQL-based discrepancy analytics
- Interactive Streamlit dashboard
- Automated Excel report generation
- Automated unit and integration tests

## System Architecture

```mermaid
flowchart TD
    A[Ledger CSV] --> C[Input Validation]
    B[Bank Statement CSV] --> C
    C --> D[Python Reconciliation Engine]
    D --> E[Exception Detection]
    E --> F[Intelligent Matcher]
    D --> G[SQLite Database]
    F --> G
    G --> H[SQL Analytics]
    H --> I[Streamlit Dashboard]
    H --> J[Excel Reports]
```

## Technology Stack

- Python
- Pandas
- SQL and SQLite
- Streamlit
- OpenPyXL
- Pytest

## Getting Started

Clone the repository:

```bash
git clone https://github.com/ManasBhat3166/ReconIQ.git
cd ReconIQ
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the CLI:

```bash
python main.py
```

Launch the dashboard:

```bash
python -m streamlit run app.py
```

Run automated tests:

```bash
python -m pytest -v
```

## Sample Results

| Metric | Result |
|---|---:|
| Ledger records | 8 |
| Bank records | 9 |
| Distinct references | 10 |
| Exact matches | 3 |
| Exceptions | 7 |
| Potential matches | 1 |
| Measured amount discrepancy | INR 500 |

## Financial Data Integrity

ReconIQ uses Decimal arithmetic for transaction amounts
and integer paise for SQLite storage.

Potential matches require manual verification and
are never automatically approved.

## Limitations

- Demonstration uses synthetic financial data.
- Current input format supports positive INR amounts.
- Matching scores are rule-based similarity measures.
- Public mode disables uploads and persistent history.
- This is a portfolio prototype, not a production
  banking reconciliation system.

## Author

Manas Bhat