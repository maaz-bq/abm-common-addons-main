# How to Run the Sales Tests

Step-by-step guide for running `abm_test_suite` and reading the results.

---

## Before you start

| Requirement | Details |
|-------------|---------|
| Addons path | Must include `/odoo/custom/13.0/abm-common-addons-wt8` |
| Python env | e.g. `/odoo/env_gdltest/bin/python` |
| Database | A copy of your ABM DB (never run destructive tests on production first) |
| Module installed | `abm_test_suite` |

---

## First-time install + run

Replace `YOUR_DATABASE` and config path for your environment (`odoo-13_ael8.conf`, `odoo-13_ael6.conf`, etc.):

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  --config=/odoo/odoo-13_ael8.conf \
  -d YOUR_DATABASE \
  -i abm_test_suite \
  --test-enable --stop-after-init \
  --test-tags=sale_flow \
  --http-port=18018 \
  --logfile=/tmp/abm_sale_tests.log
```

- `-i abm_test_suite` — install the test module (first time only).
- `--test-enable` — run unit tests during this startup.
- `--stop-after-init` — exit when done (no long-running server).
- `--test-tags=sale_flow` — sales tests only (29 tests).
- `--http-port` — use any free port.

---

## After code changes (usual workflow)

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  --config=/odoo/odoo-13_ael8.conf \
  -d YOUR_DATABASE \
  -u abm_test_suite \
  --test-enable --stop-after-init \
  --test-tags=sale_flow \
  --http-port=18018 \
  --logfile=/tmp/abm_sale_tests.log
```

Use `-u abm_test_suite` (update) instead of `-i` when the module is already installed.

If you changed **dependencies** (e.g. `custom_sale`, `custom_stock`), update those too:

```bash
-u custom_sale,custom_stock,abm_test_suite
```

---

## Tag reference

| Tag | What runs |
|-----|-----------|
| `sale_flow` | Stock/delivery sales regression tests |
| `sale_approval` | Multilevel SO approval security and workflow tests |
| `gm_credit_approval` | GM credit request / approve / reject and pipeline tests |
| `abm_test_suite` | All ABM tests (sales + approval + GM credit; purchase/MRP later) |
| `-sale_flow` | Exclude sales (when other suites exist) |

Example — approval and GM credit (recommended after security changes):

```bash
--test-tags=sale_approval,gm_credit_approval
```

For a **plain-language explanation** of these tests (what to expect, how to read results), see [approval-and-security-tests-guide.md](approval-and-security-tests-guide.md).

Example — everything in the module:

```bash
--test-tags=abm_test_suite
```

---

## How to know tests passed

### ✅ Pass

Log contains lines like:

```text
Ran 29 tests in ...
All post-tested in ...s
```

And **does not** contain:

```text
Module abm_test_suite: 1 failures, 0 errors
```

### ❌ Fail

Look for:

```text
FAIL: TestSaleFullDelivery.test_full_delivery_creates_invoice_and_clears_reserve
ERROR: TestSaleReturn.test_partial_return
Module abm_test_suite: X failures, Y errors
```

Open the log file and search **upward** from the `FAIL` / `ERROR` line for the traceback and `AssertionError` message.

---

## Common startup problems (before any test runs)

### `column res_partner.customer_latitude does not exist`

The database schema is behind the installed code. Upgrade once:

```bash
-u customer_visit_plan,abm_test_suite \
  --test-enable --stop-after-init --test-tags=sale_flow
```

### `Ran 0 tests`

Usually means test modules were not discovered. Ensure `tests/__init__.py` imports files whose names start with `test_`. Contact dev if this persists after update.

### Port already in use

Change `--http-port=18019` (or any free port).

---

## When to run tests

| Situation | Run? |
|-----------|------|
| Before merging sales/stock/accounting changes | **Yes** |
| After upgrading `custom_sale` or `custom_stock` | **Yes** |
| Before production deploy (on staging DB copy) | **Yes** |
| Only changed a report PDF layout | Optional |
| Changed unrelated HR module | Optional |

---

## Manual UI verification (recommended after tests pass)

Automated tests use simplified data (one branch, untracked products, admin user). On staging, also verify:

1. Create real SO with your branch and customer → confirm → deliver.
2. Partial delivery with backorder from barcode screen (if you use manual serial module).
3. Return with barcode mode vs All Product mode.
4. Credit sale with limit check (not fully automated — see gaps doc).

Use [sales-workflow-guide.md](sales-workflow-guide.md) as the checklist.

---

## Where test code lives

```text
abm_test_suite/tests/sale/
  common.py                    ← shared setup (products, stock, helpers)
  test_sale_order_confirm.py
  test_sale_full_delivery.py
  test_sale_partial_delivery.py
  test_sale_return.py
  test_sale_journal_entries.py
  test_sale_reserve_stock.py
  test_sale_service_lines.py
  test_sale_guards.py
```

Each test method name describes the scenario. See [test-scenarios.md](test-scenarios.md) for the full list.
