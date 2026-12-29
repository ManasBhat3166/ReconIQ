import sqlite3

from io import BytesIO
from decimal import Decimal

import pandas as pd
import pytest

from openpyxl import load_workbook

from reconiq.check_inputs import load_transactions, DATA_DIR
from reconiq.engine import reconcile
from reconiq.matcher import find_potential_matches

from reconiq.database import (
    save_run,
    get_analytics,
    get_run_history
)

from reconiq.reporting import build_excel_report


@pytest.fixture
def sample_data():

    ledger = load_transactions(DATA_DIR / "ledger.csv")
    bank = load_transactions(DATA_DIR / "bank_statement.csv")

    return ledger, bank


def test_reconciliation_statuses(sample_data):

    ledger, bank = sample_data

    results = reconcile(ledger, bank)

    statuses = dict(zip(
        results["transaction_ref"],
        results["status"]
    ))

    expected = {
        "TX1001": "MATCHED",
        "TX1002": "AMOUNT_MISMATCH",
        "TX1003": "MISSING_IN_BANK",
        "TX1004": "DUPLICATE_REFERENCE",
        "TX1005": "DATE_MISMATCH",
        "TX1006": "MISSING_IN_BANK",
        "TX1007": "MATCHED",
        "TX1008": "MATCHED",
        "TX1060": "UNMATCHED_BANK",
        "TX9999": "UNMATCHED_BANK"
    }

    assert statuses == expected


def test_amount_difference(sample_data):

    ledger, bank = sample_data

    results = reconcile(ledger, bank)

    row = results[
        results["transaction_ref"] == "TX1002"
    ].iloc[0]

    assert row["difference"] == Decimal("-500.00")


def test_duplicate_reference(sample_data):

    ledger, bank = sample_data

    results = reconcile(ledger, bank)

    row = results[
        results["transaction_ref"] == "TX1004"
    ].iloc[0]

    assert row["bank_count"] == 2
    assert row["status"] == "DUPLICATE_REFERENCE"
    assert pd.isna(row["difference"])


def test_combined_mismatch(sample_data):

    ledger, bank = sample_data

    bank.loc[
        bank["transaction_ref"] == "TX1002",
        "date"
    ] = "2026-12-22"

    results = reconcile(ledger, bank)

    row = results[
        results["transaction_ref"] == "TX1002"
    ].iloc[0]

    assert row["status"] == "AMOUNT_AND_DATE_MISMATCH"


def test_intelligent_matching(sample_data):

    ledger, bank = sample_data

    results = reconcile(ledger, bank)

    candidates = find_potential_matches(
        ledger, bank, results
    )

    assert len(candidates) == 1

    candidate = candidates.iloc[0]

    assert candidate["ledger_ref"] == "TX1006"
    assert candidate["bank_ref"] == "TX1060"
    assert candidate["match_score"] == 100

    assert candidate["status"] == "REVIEW_REQUIRED"

    assert len(
        results[results["status"] == "MATCHED"]
    ) == 3


def test_ambiguous_matching(sample_data):

    ledger, bank = sample_data

    extra = bank[
        bank["transaction_ref"] == "TX1060"
    ].copy()

    extra["record_id"] = "B010"
    extra["transaction_ref"] = "TX1061"

    bank = pd.concat(
        [bank, extra],
        ignore_index=True
    )

    results = reconcile(ledger, bank)

    candidates = find_potential_matches(
        ledger, bank, results
    )

    assert len(candidates) == 2

    assert (
        candidates["status"] == "AMBIGUOUS_REVIEW"
    ).all()


@pytest.mark.parametrize(
    "column,value",
    [
        ("amount", "1250.01"),
        ("date", "2026-12-26")
    ]
)
def test_incompatible_candidates(
    sample_data, column, value
):

    ledger, bank = sample_data

    bank.loc[
        bank["transaction_ref"] == "TX1060",
        column
    ] = value

    results = reconcile(ledger, bank)

    candidates = find_potential_matches(
        ledger, bank, results
    )

    assert candidates.empty


@pytest.mark.parametrize(
    "case",
    [
        "missing_column",
        "empty_dataset",
        "duplicate_id",
        "invalid_date",
        "fractional_paise"
    ]
)
def test_invalid_inputs(sample_data, tmp_path, case):

    ledger, _ = sample_data

    invalid = ledger.copy()

    if case == "missing_column":
        invalid = invalid.drop(columns=["amount"])

    elif case == "empty_dataset":
        invalid = invalid.iloc[0:0]

    elif case == "duplicate_id":
        invalid.loc[1, "record_id"] = invalid.loc[
            0, "record_id"
        ]

    elif case == "invalid_date":
        invalid.loc[0, "date"] = "invalid-date"

    elif case == "fractional_paise":
        invalid.loc[0, "amount"] = "5000.001"

    path = tmp_path / "invalid.csv"

    invalid.to_csv(path, index=False)

    with pytest.raises(ValueError):
        load_transactions(path)


def test_database_persistence(sample_data, tmp_path):

    ledger, bank = sample_data

    results = reconcile(ledger, bank)

    candidates = find_potential_matches(
        ledger, bank, results
    )

    db_path = tmp_path / "test.db"

    first_run = save_run(
        ledger, bank, results, candidates, db_path
    )

    second_run = save_run(
        ledger, bank, results, candidates, db_path
    )

    analytics = get_analytics(first_run, db_path)

    assert first_run != second_run

    assert analytics["total_references"] == 10
    assert analytics["matched"] == 3
    assert analytics["exceptions"] == 7
    assert analytics["match_rate"] == 30.0
    assert analytics["discrepancy_paise"] == 50000
    assert analytics["potential_matches"] == 1

    assert len(get_run_history(db_path)) == 2


def test_database_rollback(sample_data, tmp_path):

    ledger, bank = sample_data

    results = reconcile(ledger, bank)

    candidates = find_potential_matches(
        ledger, bank, results
    )

    candidates.loc[0, "ledger_ref"] = "INVALID_REF"

    db_path = tmp_path / "rollback.db"

    with pytest.raises(sqlite3.IntegrityError):

        save_run(
            ledger, bank, results, candidates, db_path
        )

    assert get_run_history(db_path) == []


def test_excel_report(sample_data, tmp_path):

    ledger, bank = sample_data

    results = reconcile(ledger, bank)

    candidates = find_potential_matches(
        ledger, bank, results
    )

    db_path = tmp_path / "report.db"

    run_id = save_run(
        ledger, bank, results, candidates, db_path
    )

    analytics = get_analytics(run_id, db_path)

    report = build_excel_report(
        run_id, analytics, results, candidates
    )

    workbook = load_workbook(BytesIO(report))

    assert workbook.sheetnames == [
        "Summary",
        "Reconciliation",
        "Match Suggestions"
    ]

    assert workbook["Reconciliation"].max_row == 11

    assert workbook["Match Suggestions"].max_row == 2


def test_excel_formula_safety(sample_data, tmp_path):

    ledger, bank = sample_data

    results = reconcile(ledger, bank)

    candidates = find_potential_matches(
        ledger, bank, results
    )

    results.loc[0, "reason"] = "=1+1"

    db_path = tmp_path / "formula.db"

    run_id = save_run(
        ledger, bank, results, candidates, db_path
    )

    analytics = get_analytics(run_id, db_path)

    report = build_excel_report(
        run_id, analytics, results, candidates
    )

    workbook = load_workbook(BytesIO(report))

    sheet = workbook["Reconciliation"]

    headers = [
        cell.value for cell in sheet[1]
    ]

    reason_column = headers.index("reason") + 1

    cell = sheet.cell(2, reason_column)

    assert cell.data_type != "f"
    assert cell.value == "'=1+1"