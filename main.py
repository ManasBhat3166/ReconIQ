from reconiq.reporting import save_excel_report
from reconiq.check_inputs import (
    load_transactions,
    DATA_DIR
)
from reconiq.database import (
    save_run,
    get_analytics,
    get_run_history
)

from decimal import Decimal

from reconiq.engine import reconcile
from reconiq.matcher import find_potential_matches


def main():

    print("\n======================================")
    print("      ReconIQ Reconciliation Engine")
    print("======================================\n")

    ledger = load_transactions(
        DATA_DIR / "ledger.csv"
    )

    bank = load_transactions(
        DATA_DIR / "bank_statement.csv"
    )

    # Phase 2: Exact reference reconciliation
    results = reconcile(ledger, bank)

    print("\n=== RECONCILIATION RESULTS ===\n")

    columns = [
        "transaction_ref",
        "ledger_amount",
        "bank_amount",
        "difference",
        "status"
    ]

    print(
        results[columns].to_string(
            index=False,
            na_rep="-"
        )
    )

    print("\n=== RECONCILIATION SUMMARY ===\n")

    print(
        results["status"].value_counts().to_string()
    )

    matched_count = len(
        results[results["status"] == "MATCHED"]
    )

    exceptions = len(results) - matched_count

    match_rate = (
        matched_count / len(results) * 100
        if len(results) else 0
    )

    print(f"\nTotal references: {len(results)}")
    print(f"Matched references: {matched_count}")
    print(f"Exceptions: {exceptions}")
    print(f"Exact match rate: {match_rate:.2f}%")

    # Phase 3: Intelligent exception matching
    candidates = find_potential_matches(
        ledger,
        bank,
        results
    )

    print("\n=== INTELLIGENT MATCH SUGGESTIONS ===\n")

    if candidates.empty:

        print("No potential matches found.")

    else:

        print(candidates.to_string(index=False))

        print(
            f"\nPotential matches: {len(candidates)}"
        )

        print(
            "All suggested matches require manual review."
        )

    # Phase 4: Database persistence

    run_id = save_run(
        ledger,
        bank,
        results,
        candidates
    )

    analytics = get_analytics(run_id)

    print("\n=== SQL DATABASE ANALYTICS ===\n")

    print(f"Run ID: {run_id}")

    print(
        f"Total References: {analytics['total_references']}"
    )

    print(f"Matched: {analytics['matched']}")

    print(f"Exceptions: {analytics['exceptions']}")

    print(f"Match Rate: {analytics['match_rate']}%")

    discrepancy = (
        Decimal(analytics["discrepancy_paise"]) / 100
    )

    print(
        f"Measured Amount Discrepancy: INR {discrepancy:.2f}"
    )

    print(
        f"Potential Matches: {analytics['potential_matches']}"
    )

    print("\n=== RECONCILIATION RUN HISTORY ===\n")

    for run in get_run_history():

        print(
            f"Run #{run['run_id']} | "
            f"References: {run['total_references']} | "
            f"Matched: {run['matched']}"
        )

    print("\nResults saved successfully to SQLite.")
    
    report_path = save_excel_report(
        run_id,
        analytics,
        results,
        candidates
    )

    print(f"\nExcel report generated: {report_path}")

if __name__ == "__main__":
    main()