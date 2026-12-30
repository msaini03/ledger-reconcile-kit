# Ledger Reconcile Kit

A deterministic, local Python CLI for reconciling two small CSV ledgers with exact fixed-scale decimal arithmetic. Built as a standalone educational demonstration using **fictional records only**. Standard library only; no cloud service, key, database, telemetry or request to an AI API.

## Run

Requires Python 3.10+. From this directory:

```sh
python reconcile.py examples/left.csv examples/right.csv
python -m unittest discover -s tests -v
```

The included demonstration has 6 reference groups: 1 match and 5 exceptions (one each of duplicate reference, missing left, missing right, currency mismatch and amount mismatch). It also includes signed credits. A result is JSON on stdout.

| Input column | Rule |
|---|---|
| reference | Case-sensitive non-empty identifier, trimmed, up to 256 characters |
| currency | Three uppercase ASCII letters; format only, not an ISO validation claim |
| amount | Signed decimal with up to 15 whole and 2 fractional digits; parsed into integer hundredths |

Header columns can be reordered but must be exactly these three. UTF-8 or UTF-8 BOM is supported. Files above 10 MiB or 100,000 records are rejected. No rounding, exchange conversion, or guessing which duplicate entry is correct; each duplicate group is held. The same reference across two currencies is flagged, not netted. This is intentionally a two-decimal system; do not use it for currencies or transactions requiring a different decimal scale without extension and review.

## Interfaces

```sh
python reconcile.py left.csv right.csv --strict
python reconcile.py left.csv right.csv --details
```

Exit 0 = successfully processed (not necessarily reconciled). With `--strict`, exit 1 = exceptions exist. Exit 2 = invalid input or command usage. `--details` opts into printing raw reference identifiers, never source amount values. The default prints counts only. An empty valid CSV is allowed and is **not** proof that a real financial reconciliation is complete.

## Privacy and limitations

Input remains on the machine; values are never transmitted. Keep data outside this public repository, do not commit actual financial records, and treat detailed local output as sensitive. No payment, settlement, bookkeeping transaction posting, tax advice, audit certification, fraud assessment, or bank integration. The tool cannot infer missing source data or verify its provenance. Review all exceptions with the original source owner and an appropriately qualified professional where needed.

Released under MIT; see LICENSE.
