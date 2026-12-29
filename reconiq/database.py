import sqlite3

from pathlib import Path
from decimal import Decimal
from datetime import datetime, timezone
from contextlib import contextmanager

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "database" / "reconiq.db"


@contextmanager
def get_connection(db_path=DB_PATH):

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(db_path)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def initialize_database(db_path=DB_PATH):

    with get_connection(db_path) as conn:

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS reconciliation_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                ledger_count INTEGER NOT NULL,
                bank_count INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reconciliation_results (
                run_id INTEGER NOT NULL,
                transaction_ref TEXT NOT NULL,
                ledger_count INTEGER NOT NULL,
                bank_count INTEGER NOT NULL,
                ledger_amount_paise INTEGER,
                bank_amount_paise INTEGER,
                difference_paise INTEGER,
                status TEXT NOT NULL,
                reason TEXT NOT NULL,

                PRIMARY KEY (run_id, transaction_ref),

                FOREIGN KEY (run_id)
                    REFERENCES reconciliation_runs(run_id)
            );

            CREATE TABLE IF NOT EXISTS match_candidates (
                candidate_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                ledger_ref TEXT NOT NULL,
                bank_ref TEXT NOT NULL,
                amount_paise INTEGER NOT NULL,
                currency TEXT NOT NULL,
                date_difference INTEGER NOT NULL,
                description_similarity REAL NOT NULL,
                match_score INTEGER NOT NULL,
                status TEXT NOT NULL,
                reason TEXT NOT NULL,

                FOREIGN KEY (run_id, ledger_ref)
                    REFERENCES reconciliation_results(
                        run_id, transaction_ref
                    ),

                FOREIGN KEY (run_id, bank_ref)
                    REFERENCES reconciliation_results(
                        run_id, transaction_ref
                    )
            );

            CREATE INDEX IF NOT EXISTS idx_results_status
            ON reconciliation_results(run_id, status);

            CREATE INDEX IF NOT EXISTS idx_candidates_run
            ON match_candidates(run_id);
        """)


def to_paise(value):

    if pd.isna(value):
        return None

    paise = Decimal(str(value)) * 100

    if paise != paise.to_integral_value():
        raise ValueError(
            f"Amount has more than two decimal places: {value}"
        )

    return int(paise)


def save_run(
    ledger,
    bank,
    results,
    candidates,
    db_path=DB_PATH
):

    initialize_database(db_path)

    with get_connection(db_path) as conn:

        cursor = conn.execute("""
            INSERT INTO reconciliation_runs (
                created_at,
                ledger_count,
                bank_count
            )
            VALUES (?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(),
            len(ledger),
            len(bank)
        ))

        run_id = cursor.lastrowid

        result_rows = []

        for row in results.to_dict("records"):

            result_rows.append((
                run_id,
                row["transaction_ref"],
                row["ledger_count"],
                row["bank_count"],
                to_paise(row["ledger_amount"]),
                to_paise(row["bank_amount"]),
                to_paise(row["difference"]),
                row["status"],
                row["reason"]
            ))

        conn.executemany("""
            INSERT INTO reconciliation_results
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, result_rows)

        candidate_rows = []

        for row in candidates.to_dict("records"):

            candidate_rows.append((
                run_id,
                row["ledger_ref"],
                row["bank_ref"],
                to_paise(row["amount"]),
                row["currency"],
                row["date_difference"],
                row["description_similarity"],
                row["match_score"],
                row["status"],
                row["reason"]
            ))

        conn.executemany("""
            INSERT INTO match_candidates (
                run_id,
                ledger_ref,
                bank_ref,
                amount_paise,
                currency,
                date_difference,
                description_similarity,
                match_score,
                status,
                reason
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, candidate_rows)

    return run_id


def get_analytics(run_id, db_path=DB_PATH):

    with get_connection(db_path) as conn:

        summary = conn.execute("""
            SELECT
                COUNT(*) AS total_references,

                COALESCE(SUM(
                    CASE WHEN status = 'MATCHED'
                    THEN 1 ELSE 0 END
                ), 0) AS matched,

                COALESCE(SUM(
                    CASE WHEN status != 'MATCHED'
                    THEN 1 ELSE 0 END
                ), 0) AS exceptions,

                COALESCE(ROUND(
                    100.0 * SUM(
                        CASE WHEN status = 'MATCHED'
                        THEN 1 ELSE 0 END
                    ) / NULLIF(COUNT(*), 0),
                    2
                ), 0) AS match_rate,

                COALESCE(SUM(
                    ABS(difference_paise)
                ), 0) AS discrepancy_paise

            FROM reconciliation_results
            WHERE run_id = ?
        """, (run_id,)).fetchone()

        candidate_count = conn.execute("""
            SELECT COUNT(*) AS total
            FROM match_candidates
            WHERE run_id = ?
        """, (run_id,)).fetchone()["total"]

        analytics = dict(summary)

        analytics["potential_matches"] = candidate_count

        return analytics


def get_run_history(db_path=DB_PATH):

    with get_connection(db_path) as conn:

        rows = conn.execute("""
            SELECT
                r.run_id,
                r.created_at,
                r.ledger_count,
                r.bank_count,
                COUNT(t.transaction_ref) AS total_references,

                SUM(
                    CASE WHEN t.status = 'MATCHED'
                    THEN 1 ELSE 0 END
                ) AS matched

            FROM reconciliation_runs r

            LEFT JOIN reconciliation_results t
                ON r.run_id = t.run_id

            GROUP BY
                r.run_id,
                r.created_at,
                r.ledger_count,
                r.bank_count

            ORDER BY r.run_id DESC
        """).fetchall()

        return [dict(row) for row in rows]