from io import BytesIO
from pathlib import Path
from decimal import Decimal

import pandas as pd

from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment
)


def safe_excel_text(value):

    if isinstance(value, str):

        if value.lstrip().startswith(
            ("=", "+", "-", "@")
        ):
            return "'" + value

    return value


def prepare_dataframe(df, amount_columns):

    prepared = df.copy()

    for column in amount_columns:

        if column in prepared.columns:

            prepared[column] = pd.to_numeric(
                prepared[column]
            )

    for column in prepared.columns:

        prepared[column] = prepared[column].map(
            safe_excel_text
        )

    return prepared


def build_excel_report(
    run_id,
    analytics,
    results,
    candidates
):

    output = BytesIO()

    discrepancy = (
        Decimal(analytics["discrepancy_paise"]) / 100
    )

    summary = pd.DataFrame({
        "Metric": [
            "Run ID",
            "Total References",
            "Matched References",
            "Exceptions",
            "Match Rate (%)",
            "Amount Discrepancy (INR)",
            "Potential Matches"
        ],
        "Value": [
            run_id,
            analytics["total_references"],
            analytics["matched"],
            analytics["exceptions"],
            analytics["match_rate"],
            float(discrepancy),
            analytics["potential_matches"]
        ]
    })

    report_results = prepare_dataframe(
        results,
        ["ledger_amount", "bank_amount", "difference"]
    )

    report_candidates = prepare_dataframe(
        candidates,
        ["amount"]
    )

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        summary.to_excel(
            writer,
            sheet_name="Summary",
            index=False
        )

        report_results.to_excel(
            writer,
            sheet_name="Reconciliation",
            index=False
        )

        report_candidates.to_excel(
            writer,
            sheet_name="Match Suggestions",
            index=False
        )

        for sheet in writer.book.worksheets:

            sheet.freeze_panes = "A2"

            sheet.auto_filter.ref = sheet.dimensions

            for cell in sheet[1]:

                cell.fill = PatternFill(
                    fill_type="solid",
                    fgColor="16324F"
                )

                cell.font = Font(
                    color="FFFFFF",
                    bold=True
                )

                cell.alignment = Alignment(
                    horizontal="center"
                )

            for column in sheet.columns:

                max_length = max(
                    len(str(cell.value or ""))
                    for cell in column
                )

                sheet.column_dimensions[
                    column[0].column_letter
                ].width = min(max_length + 4, 55)

            amount_headers = {
                "ledger_amount",
                "bank_amount",
                "difference",
                "amount"
            }

            for cell in sheet[1]:

                if cell.value in amount_headers:

                    for row in range(
                        2, sheet.max_row + 1
                    ):
                        sheet.cell(
                            row,
                            cell.column
                        ).number_format = "#,##0.00"

    return output.getvalue()


def save_excel_report(
    run_id,
    analytics,
    results,
    candidates
):

    reports_dir = (
        Path(__file__).resolve().parent.parent
        / "reports"
    )

    reports_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path = (
        reports_dir / f"reconciliation_run_{run_id}.xlsx"
    )

    report_path.write_bytes(
        build_excel_report(
            run_id,
            analytics,
            results,
            candidates
        )
    )

    return report_path