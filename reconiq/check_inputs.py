from pathlib import Path
from decimal import Decimal, InvalidOperation

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

REQUIRED_COLUMNS = {
    "record_id",
    "transaction_ref",
    "date",
    "amount",
    "currency",
    "description"
}


def load_transactions(file_path):
    df = pd.read_csv(
        file_path,
        dtype=str,
        keep_default_na=False
    )

    missing_columns = REQUIRED_COLUMNS - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing columns: {missing_columns}"
        )
    if df.empty:
        raise ValueError("No transactions found")

    for column in REQUIRED_COLUMNS:
        df[column] = df[column].str.strip()

    if df[list(REQUIRED_COLUMNS)].eq("").any().any():
        raise ValueError("Empty fields detected")

    if df["record_id"].duplicated().any():
        raise ValueError("Duplicate record IDs detected")

    df["date"] = pd.to_datetime(
        df["date"],
        format="%Y-%m-%d",
        errors="raise"
    ).dt.strftime("%Y-%m-%d")

    for amount in df["amount"]:
        try:
            value = Decimal(amount)

            if not value.is_finite() or value <= 0:
                raise ValueError(f"Invalid amount: {amount}")
            paise = value * 100

            if paise != paise.to_integral_value():
                raise ValueError(
                    f"Invalid decimal precision: {amount}"
                )

        except InvalidOperation:
            raise ValueError(f"Invalid amount: {amount}")

    if not df["currency"].eq("INR").all():
        raise ValueError("Unsupported currency")

    print(f"[PASS] {file_path.name}")
    print(f"       Records: {len(df)}")

    return df


def main():
    print("\n=== ReconIQ Input Validation ===\n")

    ledger = load_transactions(DATA_DIR / "ledger.csv")

    bank = load_transactions(DATA_DIR / "bank_statement.csv")

    print(f"\nLedger records: {len(ledger)}")
    print(f"Bank records: {len(bank)}")

    print("\nAll input validations passed.")


if __name__ == "__main__":
    main()