# ABM Test Suite — Technical SOP (short)

Full user documentation is in [README.md](README.md).

---

## Run sales tests

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  --config=/odoo/odoo-13_ael8.conf \
  -d YOUR_DATABASE \
  -u abm_test_suite \
  --test-enable --stop-after-init \
  --test-tags=sale_flow \
  --http-port=18018
```

| Flag | Purpose |
|------|---------|
| `-i abm_test_suite` | First install |
| `-u abm_test_suite` | After code changes |
| `--test-tags=sale_flow` | 29 sales tests |
| `--test-tags=abm_test_suite` | All ABM tests |

**Pass:** `Ran 29 tests` — no `Module abm_test_suite: X failures`.

**Schema fix:** `-u customer_visit_plan` if `customer_latitude` column missing.

---

## File map

```text
abm_test_suite/
  docs/                         ← user documentation
  tests/
    __init__.py                 ← imports test_* modules (required for discovery)
    sale/
      common.py
      test_sale_*.py            ← 8 files, 29 tests
```

---

## Doc index

| File | Use |
|------|-----|
| [README.md](README.md) | Start here |
| [sales-workflow-guide.md](sales-workflow-guide.md) | Business workflow |
| [how-to-run-tests.md](how-to-run-tests.md) | Commands & pass/fail |
| [test-scenarios.md](test-scenarios.md) | All 29 scenarios |
| [troubleshooting-failures.md](troubleshooting-failures.md) | Failure → fix |
| [gaps-and-blind-spots.md](gaps-and-blind-spots.md) | What tests miss |
