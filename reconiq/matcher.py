from collections import defaultdict, Counter
from datetime import date
from decimal import Decimal
from difflib import SequenceMatcher

import pandas as pd


MATCH_THRESHOLD = 80
MAX_DATE_DIFFERENCE = 1


def description_similarity(first, second):

    first = " ".join(first.lower().split())
    second = " ".join(second.lower().split())

    return SequenceMatcher(
        None,
        first,
        second
    ).ratio()


def find_potential_matches(ledger, bank, results):

    missing_references = set(
        results.loc[
            results["status"] == "MISSING_IN_BANK",
            "transaction_ref"
        ]
    )

    unmatched_references = set(
        results.loc[
            results["status"] == "UNMATCHED_BANK",
            "transaction_ref"
        ]
    )

    missing_ledger = ledger[
        ledger["transaction_ref"].isin(
            missing_references
        )
    ]

    unmatched_bank = bank[
        bank["transaction_ref"].isin(
            unmatched_references
        )
    ]

    # Index unmatched bank records by currency and amount
    bank_index = defaultdict(list)

    for record in unmatched_bank.to_dict("records"):

        key = (
            record["currency"],
            Decimal(record["amount"])
        )

        bank_index[key].append(record)

    candidates = []

    for ledger_record in missing_ledger.to_dict("records"):

        amount = Decimal(ledger_record["amount"])

        key = (
            ledger_record["currency"],
            amount
        )

        possible_records = bank_index.get(key, [])

        for bank_record in possible_records:

            ledger_date = date.fromisoformat(
                ledger_record["date"]
            )

            bank_date = date.fromisoformat(
                bank_record["date"]
            )

            date_difference = abs(
                (ledger_date - bank_date).days
            )

            if date_difference > MAX_DATE_DIFFERENCE:
                continue

            similarity = description_similarity(
                ledger_record["description"],
                bank_record["description"]
            )

            amount_score = 50

            date_score = (
                25 if date_difference == 0 else 15
            )

            description_score = round(
                similarity * 25
            )

            total_score = (
                amount_score
                + date_score
                + description_score
            )

            if total_score < MATCH_THRESHOLD:
                continue

            candidates.append({
                "ledger_ref": ledger_record["transaction_ref"],
                "bank_ref": bank_record["transaction_ref"],
                "amount": amount,
                "currency": ledger_record["currency"],
                "date_difference": date_difference,
                "description_similarity": round(
                    similarity * 100, 2
                ),
                "match_score": total_score,
                "status": "REVIEW_REQUIRED",
                "reason": (
                    f"Amount: {amount_score}/50, "
                    f"Date: {date_score}/25, "
                    f"Description: {description_score}/25"
                )
            })

    # Identify candidates involved in multiple matches
    ledger_counts = Counter(
        item["ledger_ref"] for item in candidates
    )

    bank_counts = Counter(
        item["bank_ref"] for item in candidates
    )

    for candidate in candidates:

        if (
            ledger_counts[candidate["ledger_ref"]] > 1
            or bank_counts[candidate["bank_ref"]] > 1
        ):
            candidate["status"] = "AMBIGUOUS_REVIEW"

    columns = [
        "ledger_ref",
        "bank_ref",
        "amount",
        "currency",
        "date_difference",
        "description_similarity",
        "match_score",
        "status",
        "reason"
    ]

    return pd.DataFrame(
        candidates,
        columns=columns
    ).sort_values(
        "match_score",
        ascending=False
    ).reset_index(drop=True)