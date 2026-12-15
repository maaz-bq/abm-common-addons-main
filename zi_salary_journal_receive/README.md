# ZI Salary Journal Receive (company ERP — Odoo 13)

Receives salary journal **slices** from HRMS through **S2S Peer** and
creates **draft** vouchers for Finance to post.

Pair: `zi_salary_journal_send` on HRMS.

Design: `docs/abm-hrms/07-salary-journal-to-company-erp.md`.

## Status

| Piece | Status |
| --- | --- |
| Accrual receive API (`/zi/salary_journal`) | This version (P2) |
| Idempotency on `account.move.ref` | Done |
| Employee lookup only (no create) | Done |
| Other-rule layouts (TDS / PF / bank / cash) | Later phase |

## Endpoint

`POST /zi/salary_journal` — Bearer via S2S Peer inbound trust.

Payload (Accrual):

```json
{
  "layout": "accrual",
  "idempotency_key": "…",
  "journal_code": "JRV",
  "date": "2026-07-31",
  "narration": "Salary …",
  "debit_account_code": "52170000-001",
  "credit_account_code": "22410000-007",
  "set_expense_location": false,
  "expense_location_code": "",
  "employees": [
    {"id_card_no": "498", "amount": 50000, "label": "Salary accrued July-26"}
  ]
}
```

Result: `{outcome: created|already_exists, move_name, move_id}`.

## Depends

`bquick_s2s_peer`, `account`, `hr`, `stock`, `zi_employee_sync_receive`
