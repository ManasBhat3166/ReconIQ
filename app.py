import os

from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal

import pandas as pd
import streamlit as st

from reconiq.check_inputs import (
    load_transactions,
    DATA_DIR
)

from reconiq.engine import reconcile

from reconiq.matcher import find_potential_matches

from reconiq.database import (
    save_run,
    get_analytics,
    get_run_history
)

from reconiq.reporting import build_excel_report


LOCAL_MODE = os.getenv("RECONIQ_LOCAL_MODE") == "1"
st.set_page_config(
    page_title="ReconIQ",
    page_icon="📊",
    layout="wide"
)

st.title("ReconIQ")

st.caption(
    "Financial Transaction Reconciliation "
    "& Exception Detection Engine"
)

st.sidebar.header("Data Source")

data_source = st.sidebar.radio(
    "Select input method",
    ["Sample datasets", "Upload CSV files"]
    if LOCAL_MODE
    else ["Sample datasets"]
)

if not LOCAL_MODE:

    st.sidebar.info(
        "Public demo mode — synthetic sample data only."
    )

ledger_file = None
bank_file = None

if data_source == "Upload CSV files":

    ledger_file = st.sidebar.file_uploader(
        "Upload internal ledger",
        type="csv"
    )

    bank_file = st.sidebar.file_uploader(
        "Upload bank statement",
        type="csv"
    )

st.sidebar.caption(
    "Use synthetic or anonymized financial data only. "
    "Reconciliation results are stored in SQLite."
)

run_button = st.sidebar.button(
    "Run Reconciliation",
    type="primary",
    use_container_width=True
)


if run_button:

    try:

        if data_source == "Sample datasets":

            ledger = load_transactions(
                DATA_DIR / "ledger.csv"
            )

            bank = load_transactions(
                DATA_DIR / "bank_statement.csv"
            )

        else:

            if ledger_file is None or bank_file is None:

                raise ValueError(
                    "Please upload both CSV files."
                )

            ledger_file.seek(0)
            bank_file.seek(0)

            ledger = load_transactions(ledger_file)
            bank = load_transactions(bank_file)

        if ledger.empty or bank.empty:

            raise ValueError(
                "Both CSV files must contain transactions."
            )

        with st.spinner("Reconciling transactions..."):

            results = reconcile(ledger, bank)

            candidates = find_potential_matches(
                ledger,
                bank,
                results
            )

            if LOCAL_MODE:

                run_id = save_run(
                    ledger, bank, results, candidates
                )

                analytics = get_analytics(run_id)

            else:

                with TemporaryDirectory() as temp:

                    demo_db = Path(temp) / "demo.db"

                    run_id = save_run(
                        ledger,
                        bank,
                        results,
                        candidates,
                        db_path=demo_db
                    )

                    analytics = get_analytics(
                        run_id,
                        db_path=demo_db
                    )

        st.session_state["reconciliation"] = {
            "run_id": run_id,
            "results": results,
            "candidates": candidates,
            "analytics": analytics,
            "source": data_source
        }

        st.success(
            f"Reconciliation run #{run_id} completed."
        )

    except Exception as error:

        st.error(f"Reconciliation failed: {error}")


if "reconciliation" not in st.session_state:

    st.info(
        "Select your data source and click "
        "'Run Reconciliation' to begin."
    )

else:

    run = st.session_state["reconciliation"]

    run_id = run["run_id"]
    results = run["results"]
    candidates = run["candidates"]
    analytics = run["analytics"]

    st.caption(
        f"Run #{run_id} | Source: {run['source']}"
    )

    discrepancy = (
        Decimal(analytics["discrepancy_paise"]) / 100
    )

    col1, col2, col3, col4, col5 = st.columns(5)

    col1.metric(
        "References",
        analytics["total_references"]
    )

    col2.metric(
        "Exact Match Rate",
        f"{analytics['match_rate']}%"
    )

    col3.metric(
        "Exceptions",
        analytics["exceptions"]
    )

    col4.metric(
        "Amount Discrepancy",
        f"₹{discrepancy:,.2f}"
    )

    col5.metric(
        "Potential Matches",
        analytics["potential_matches"]
    )

    st.subheader("Reconciliation Breakdown")

    status_counts = (
        results["status"]
        .value_counts()
        .rename("Transactions")
    )

    st.bar_chart(status_counts)

    tab1, tab2, tab3 = st.tabs([
        "Transaction Results",
        "Intelligent Matches",
        "Run History"
    ])

    with tab1:

        status_options = (
            ["All"]
            + sorted(results["status"].unique().tolist())
        )

        selected_status = st.selectbox(
            "Filter by status",
            status_options
        )

        filtered = results.copy()

        if selected_status != "All":

            filtered = filtered[
                filtered["status"] == selected_status
            ]

        st.dataframe(
            filtered,
            hide_index=True,
            use_container_width=True
        )

    with tab2:

        st.info(
            "Potential matches require manual review. "
            "They are not automatically reconciled."
        )

        if candidates.empty:

            st.success(
                "No potential reference matches detected."
            )

        else:

            st.dataframe(
                candidates,
                hide_index=True,
                use_container_width=True
            )

    with tab3:

        if LOCAL_MODE:

            history = pd.DataFrame(
                get_run_history()
            )

            st.dataframe(
                history,
                hide_index=True,
                use_container_width=True
            )

        else:

            st.info(
                "Persistent run history is available "
                "only in local mode."
            )

    st.divider()

    st.subheader("Export Report")

    excel_bytes = build_excel_report(
        run_id,
        analytics,
        results,
        candidates
    )

    st.download_button(
        label="Download Excel Report",
        data=excel_bytes,
        file_name=f"reconciliation_run_{run_id}.xlsx",
        mime=(
            "application/vnd.openxmlformats-officedocument"
            ".spreadsheetml.sheet"
        ),
        type="primary"
    )