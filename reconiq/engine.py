from collections import defaultdict
from decimal import Decimal

import pandas as pd


def group_transactions(df):
    groups = defaultdict(list)

    for record in df.to_dict("records"):
        groups[record["transaction_ref"]].append(record)

    return groups


def reconcile(ledger, bank):
    ledger_groups = group_transactions(ledger)
    bank_groups = group_transactions(bank)

    all_references = sorted(
        set(ledger_groups) | set(bank_groups)
    )

    results = []

    for reference in all_references:

        ledger_records = ledger_groups.get(reference, [])
        bank_records = bank_groups.get(reference, [])

        result = {
            "transaction_ref": reference,
            "ledger_count": len(ledger_records),
            "bank_count": len(bank_records),
            "ledger_amount": None,
            "bank_amount": None,
            "difference": None,
            "status": None,
            "reason": None
        }

        if len(ledger_records) == 1:
            result["ledger_amount"] = Decimal(
                ledger_records[0]["amount"]
            )

        if len(bank_records) == 1:
            result["bank_amount"] = Decimal(
                bank_records[0]["amount"]
            )

        # Case 1: Duplicate reference
        if len(ledger_records) > 1 or len(bank_records) > 1:

            result["status"] = "DUPLICATE_REFERENCE"
            result["reason"] = (
                f"Ledger records: {len(ledger_records)}, "
                f"Bank records: {len(bank_records)}"
            )

        # Case 2: Missing from bank
        elif not bank_records:

            result["status"] = "MISSING_IN_BANK"
            result["reason"] = (
                "Transaction reference not found in bank"
            )

        # Case 3: Missing from ledger
        elif not ledger_records:

            result["status"] = "UNMATCHED_BANK"
            result["reason"] = (
                "Transaction reference not found in ledger"
            )

        # Case 4: Compare matched references
        else:
            ledger_record = ledger_records[0]
            bank_record = bank_records[0]

            ledger_amount = Decimal(ledger_record["amount"])
            bank_amount = Decimal(bank_record["amount"])

            difference = bank_amount - ledger_amount

            result["difference"] = difference

            amount_mismatch = ledger_amount != bank_amount

            date_mismatch = (
                ledger_record["date"] != bank_record["date"]
            )

            if amount_mismatch and date_mismatch:

                result["status"] = "AMOUNT_AND_DATE_MISMATCH"

                result["reason"] = (
                    "Both transaction amount and date differ"
                )

            elif amount_mismatch:

                result["status"] = "AMOUNT_MISMATCH"

                result["reason"] = (
                    f"Amount difference: {difference}"
                )

            elif date_mismatch:

                result["status"] = "DATE_MISMATCH"

                result["reason"] = (
                    f"Ledger: {ledger_record['date']}, "
                    f"Bank: {bank_record['date']}"
                )

            else:

                result["status"] = "MATCHED"

                result["reason"] = (
                    "Reference, amount and date match"
                )

        results.append(result)

    return pd.DataFrame(results)