# ABM Test Suite — Documentation

Welcome. This folder explains **what the sales tests do**, **how to run them**, and **what to check when something breaks** — in plain language, not only for developers.

The `abm_test_suite` module is a **safety net** for ABM sales behaviour. Whenever you change code in sales, stock, or invoicing, run these tests. If they pass, the core sales path is still working. If they fail, the log tells you which business rule broke.

---

## Who is this for?

| Reader | Start here |
|--------|------------|
| Business / QA user | [Approval & GM credit tests (user guide)](approval-and-security-tests-guide.md) · [Sales workflow guide](sales-workflow-guide.md) |
| Developer after a code change | [How to run tests](how-to-run-tests.md) → [Troubleshooting](troubleshooting-failures.md) |
| Changed groups / approval / credit | [Approval & GM credit tests (user guide)](approval-and-security-tests-guide.md) |
| Someone planning new tests | [Test scenarios](test-scenarios.md) → [Gaps & blind spots](gaps-and-blind-spots.md) |

---

## Document map

| Document | Contents |
|----------|----------|
| [approval-and-security-tests-guide.md](approval-and-security-tests-guide.md) | **User-friendly:** multilevel approval + GM credit tests — how to run, pass/fail, what each group checks |
| [sales-workflow-guide.md](sales-workflow-guide.md) | End-to-end sales flow in ABM, what happens at each step, what the tests verify |
| [how-to-run-tests.md](how-to-run-tests.md) | Commands, pass/fail signals, manual UI checks that mirror the tests |
| [test-scenarios.md](test-scenarios.md) | All 29 scenarios: given → action → expected result |
| [troubleshooting-failures.md](troubleshooting-failures.md) | When a test fails: symptom → cause → what to check on live data |
| [gaps-and-blind-spots.md](gaps-and-blind-spots.md) | Issues that can still happen even when all tests pass |
| [SOP.md](SOP.md) | Short technical reference (run command, file map) |

---

## Quick run (sales tests only)

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  --config=/odoo/odoo-13_ael8.conf \
  -d YOUR_DATABASE \
  -u abm_test_suite \
  --test-enable --stop-after-init \
  --test-tags=sale_flow \
  --http-port=18018
```

**Pass:** log shows `Ran 29 tests` with **no** line like  
`Module abm_test_suite: X failures, Y errors`.

---

## Current coverage

| Workflow | Status | Test count |
|----------|--------|------------|
| Sales (SO → delivery → invoice → return) | ✅ Implemented | see `sale_flow` tag |
| Multilevel SO approval (groups, rules, workflow) | ✅ Implemented | see `sale_approval` tag |
| GM credit approval (exception workflow) | ✅ Implemented | see `gm_credit_approval` tag |
| Purchase | 🔜 Planned | — |
| MRP / manufacturing | 🔜 Planned | — |

---

## Modules guarded by sales tests

Changes in these addons can break sales tests — that is intentional:

- `custom_sale` — reserve stock, branch location, SO confirm behaviour
- `custom_stock` — auto invoice on delivery, backorder wizards, returns
- `custom_product_common` — product / cost fields
- `stock_barcode_manual_serial` — delivery validate / qty_done
- `zb_partner_approve` — partner must be approved to confirm SO
- `custom_common_settings` — system settings, return permissions
- `stock_account` — valuation layers and stock journal entries
- `sale_approval_core`, `sale_approval_rsm`, `sale_approval_agm`, `sale_multilevel_approval`, `sales_security` — approval pipeline and access
- `gm_credit_approval` — GM credit exception on credit sales
