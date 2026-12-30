"""Offline exact two-ledger reconciliation. No external services or persistence."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 100_000
HEADERS = {"reference", "currency", "amount"}
AMOUNT = re.compile(r"([+-]?)([0-9]{1,15})(?:\.([0-9]{1,2}))?\Z")
CURRENCY = re.compile(r"[A-Z]{3}\Z")

class InputError(ValueError):
    """Message intentionally contains no raw input values."""

@dataclass(frozen=True)
class Entry:
    reference: str
    currency: str
    cents: int

def parse_cents(value: str) -> int:
    """Parse exact fixed-scale money; reject overprecision, exponent and nondecimal input."""
    match = AMOUNT.fullmatch(value)
    if match is None:
        raise InputError("amount must be a signed decimal with at most two fractional digits")
    sign, whole, fraction = match.groups()
    cents = int(whole) * 100 + int((fraction or "").ljust(2, "0"))
    return -cents if sign == "-" else cents

def read_entries(path: Path) -> list[Entry]:
    rows: list[Entry] = []
    try:
        if path.stat().st_size > MAX_BYTES:
            raise InputError("input exceeds size limit")
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, strict=True)
            names = reader.fieldnames
            if names is None or len(names) != len(HEADERS) or set(names) != HEADERS:
                raise InputError("CSV header must contain reference,currency,amount once each")
            for line, row in enumerate(reader, 2):
                if len(rows) >= MAX_ROWS:
                    raise InputError("input exceeds row limit")
                if None in row or any(v is None for v in row.values()):
                    raise InputError(f"malformed CSV record {line}")
                ref, currency, amount = (row[k].strip() for k in ("reference", "currency", "amount"))
                if not ref or len(ref) > 256 or not CURRENCY.fullmatch(currency):
                    raise InputError(f"invalid reference or currency in record {line}")
                rows.append(Entry(ref, currency, parse_cents(amount)))
    except (OSError, UnicodeError, csv.Error):
        raise InputError("input cannot be read as valid UTF-8 CSV") from None
    return rows

def reconcile(left: list[Entry], right: list[Entry], details: bool = False) -> dict:
    """Classify reference groups without greedy matching or duplicate guessing."""
    maps = [defaultdict(list), defaultdict(list)]
    for table, entries in zip(maps, (left, right)):
        for entry in entries:
            table[entry.reference].append(entry)
    status_counts: Counter[str] = Counter()
    records = []
    for ref in sorted(set(maps[0]) | set(maps[1])):
        a, b = maps[0][ref], maps[1][ref]
        if len(a) > 1 or len(b) > 1:
            status = "duplicate_reference"
        elif not a:
            status = "missing_left"
        elif not b:
            status = "missing_right"
        elif a[0].currency != b[0].currency:
            status = "currency_mismatch"
        elif a[0].cents != b[0].cents:
            status = "amount_mismatch"
        else:
            status = "matched"
        status_counts[status] += 1
        if details:
            records.append({"reference": ref, "status": status})
    result = {
        "left_rows": len(left), "right_rows": len(right),
        "reference_groups": sum(status_counts.values()),
        "matched_groups": status_counts["matched"],
        "exception_groups": sum(status_counts.values()) - status_counts["matched"],
        "status_counts": {k: status_counts[k] for k in (
            "matched", "duplicate_reference", "missing_left", "missing_right",
            "currency_mismatch", "amount_mismatch")},
        "contains_raw_references": details,
    }
    if details:
        result["groups"] = records
    return result

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--details", action="store_true", help="Include raw references; local review only")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when any exception exists")
    args = parser.parse_args(argv)
    try:
        result = reconcile(read_entries(args.left), read_entries(args.right), args.details)
    except InputError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, ensure_ascii=True, indent=2))
    return int(args.strict and result["exception_groups"] > 0)

if __name__ == "__main__":
    raise SystemExit(main())
