# Stockroom

An auditable inventory tracker. It records every stock adjustment as an immutable transaction and derives current quantities from the transaction ledger.

## Engineering highlights

- Relational product and transaction schema with foreign keys
- Atomic stock adjustments with validation against negative inventory
- Derived low-stock and inventory-value reporting
- Immutable audit history instead of overwriting quantities
- Responsive server-rendered interface and automated tests

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app init-db
flask --app app seed
flask --app app run --debug
```

Open http://127.0.0.1:5000.

## Test

```bash
python -m unittest discover -s tests -v
```

## Design tradeoff

Current stock is calculated from the transaction ledger, favoring traceability over maximum read speed. At larger scale, a cached balance could be maintained transactionally and reconciled against the ledger.
