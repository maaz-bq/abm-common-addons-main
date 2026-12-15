# When Tests Fail — What to Check

Use this when a test **fails** or **errors**. Find the test name in the log, then follow the section below.

---

## Log says `All post-tested in 0.00s, 0 queries` (no tests ran)

This is **not** a pass — Odoo did not execute any ABM tests.

| Symptom in log | Cause | Fix |
|----------------|-------|-----|
| `0.00s, 0 queries` right after `Starting post tests` | Default tag filter is **`+standard`**; ABM tests use **`abm_test_suite`**, `sale_approval`, etc. | Add explicit tags, e.g. `--test-tags=abm_test_suite` |
| No line like `abm_test_suite running tests` | Module not **installed/updated** this run | Add `-u abm_test_suite` (first time: `-i abm_test_suite`) |
| No `loading abm_test_suite` / update lines | **`abm_test_suite` was `uninstalled`** — `-u` does nothing | Use **`-i abm_test_suite`** once, then `-u` |
| `-u` + tags but still 0 tests | Same: module never installed on this DB | Apps → install **ABM Test Suite**, or `-i abm_test_suite` |
| `sale_approval` tag but only `tests.sale.*` runs | Old test loader (fixed in current module) | Update `abm_test_suite` code and `-u abm_test_suite` again |

**Working example:**

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  --config=/odoo/odoo-13_ael8.conf \
  -d ael_prod_unit_test1 \
  -u abm_test_suite \
  --test-enable --stop-after-init \
  --test-tags=abm_test_suite \
  --http-port=18018 \
  --logfile=/tmp/abm_tests.log
```

**What a good run looks like:** log lines such as `odoo.addons.abm_test_suite.tests.sale_approval... running tests.` and `Ran NN tests in ...` with **NN > 0**.

---

## How to read a failure

1. Open the log file (`--logfile=...` or server log).
2. Search for `FAIL:` or `ERROR:`.
3. Note the **test class and method** (e.g. `TestSaleFullDelivery.test_full_delivery_creates_invoice_and_clears_reserve`).
4. Read the **AssertionError** or **exception message** — that is the business rule that broke.
5. Use the tables below to find what to verify on a live/staging SO.

---

## Failures during setup (`ERROR: setUpClass`)

These happen **before** any scenario runs — usually environment or database issues.

| Error message | Likely cause | What to do |
|---------------|--------------|------------|
| `column res_partner.customer_latitude does not exist` | DB schema out of date | Run `-u customer_visit_plan` once on that database |
| `No account found for ... on company` | Chart of accounts missing valuation/expense/revenue accounts | Ensure product category has stock accounts configured; check COA on company |
| `Need distinct stock input/output accounts` | All stock accounts point to same account | Fix category stock accounts (input ≠ output ≠ valuation) |
| `current transaction is aborted` | Earlier SQL error in same test class setup | Fix the **first** error in the log for that class |

---

## A. Confirm / reservation failures

### `test_confirm_creates_picking_and_reserves_stock`

| Assertion | Check on live system |
|-----------|---------------------|
| No picking after confirm | `sale_stock` / delivery route; product type must be storable |
| `is_reserved_stock` False | `custom_sale` confirm logic — was SO confirm overridden? |
| `order_reserve_stock` wrong | Line-level reserve on confirm in `custom_sale` |
| SO state not `done` | Custom confirm sets state done — compare with `inherited_sale_order_inherit_custom_sale.py` |

### `test_confirm_sets_branch_location_on_picking`

| Assertion | Check |
|-----------|-------|
| Wrong `location_id` | SO `shop_id` empty? Picking defaulting to main WH? Check confirm block that writes `picking_ids.location_id` |

### `test_confirm_stamps_cost_fields_on_lines`

| Assertion | Check |
|-----------|-------|
| cost_rate wrong | Product `standard_price` / `other_cost`; SO create hook that stamps line costs |

### `test_confirm_reserves_quants_when_stock_available`

| Assertion | Check |
|-----------|-------|
| reserved_quantity = 0 | Stock not at branch location; picking not assigned; negative stock module blocking |

---

## B. Full delivery failures

### `test_full_delivery_creates_invoice_and_clears_reserve`

| Assertion | Check |
|-----------|-------|
| No invoice | `custom_stock.button_validate` → `create_invoice`; backorder wizard inherit; picking linked to `sale_id` |
| Invoice qty wrong | Invoice built from `quantity_done` on moves |
| `order_reserve_stock` not 0 | `create_invoice` reserve reduction loop |
| Stock not reduced | Move not done; wrong source location; validate failed silently |

**Live checks:** Open delivery → validate → look for draft invoice on SO. Check product qty at branch.

### `test_delivery_stamps_move_cost_from_product`

| Assertion | Check |
|-----------|-------|
| move `price_unit` / `other_cost` wrong | Block in `button_validate` that copies from product (skipped for incoming PO only) |

### `test_full_delivery_creates_stock_valuation_layer`

| Assertion | Check |
|-----------|-------|
| No SVL | Category `property_valuation` must be real-time; `stock_account` installed |

### `test_invoice_line_amounts_with_discount` / `test_multi_product_delivery_invoice_lines`

| Assertion | Check |
|-----------|-------|
| Discount missing | `create_invoice` copies `sale_line_id.discount` |
| Missing product line | Move `quantity_done = 0` for that product |

---

## C. Partial delivery failures

### `test_partial_delivery_with_backorder`

| Assertion | Check |
|-----------|-------|
| Only 1 picking | Backorder wizard not processed; `stock.backorder.confirmation` inherit |
| Invoice for full qty | Partial qty_done not set before validate |
| `order_reserve_stock` wrong | Should be SO qty − delivered after first validate |

### `test_second_partial_completes_delivery`

| Assertion | Check |
|-----------|-------|
| qty_delivered stuck | Second picking not validated or wrong qty_done |

### `test_partial_no_backorder_clears_reserve`

| Assertion | Check |
|-----------|-------|
| reserve not 0 | `create_invoice(..., 'no_backorder')` path via `process_cancel_backorder` |

---

## D. Return failures

### `test_full_return_*` / `test_partial_return`

| Error / assertion | Check |
|-------------------|-------|
| AccessError on return | User needs group **Can Sales Return** (`custom_common_settings`) |
| `Please specify at least one non-zero quantity` | Return wizard type must be **All Product** (not barcode mode) |
| No credit note | Return picking validated? `create_invoice` uses `out_refund` for incoming + sale_id |
| Stock not restored | Return picking destination location; move state done |
| qty_delivered wrong | Return linked to original move; `to_refund` on return line |

**Live checks:** Return from done delivery → validate incoming return → credit note draft on SO.

### `test_return_creates_stock_journal_entry`

| Assertion | Check |
|-----------|-------|
| No journal on return | Real-time valuation; return move valued |

---

## E. Reserve stock failures

### `test_manual_reserve_after_unreserve` / `test_reserve_fails_when_insufficient_act_available`

| Error | Check |
|-------|-------|
| `Product not available for reserve` | Run **Check Availability** on lines first; `available_stock` may be stale |
| assertRaises but no error | Over-reservation allowed — check `act_available_stock` formula and other SO reserves at same branch |

### `test_cancel_so_clears_reserve`

| Error | Check |
|-------|-------|
| UserError on cancel | Picking cancel needs **Note** (`custom_stock.action_cancel`) |
| Reserve not cleared | `custom_sale.action_cancel` and picking cancel hooks |

---

## F. Service line failures

### `test_service_only_so_auto_invoices_on_confirm`

| Assertion | Check |
|-----------|-------|
| No invoice | Service product needs income account; confirm block for service-only in `custom_sale` |
| Picking created | Product type incorrectly storable |

### `test_mixed_order_service_on_first_delivery_invoice`

| Assertion | Check |
|-----------|-------|
| Service missing on invoice | `is_service_invoice` flag; service append block in `create_invoice` |

---

## G. Guard failures

### `test_unapproved_partner_cannot_confirm`

| Assertion | Check |
|-----------|-------|
| Confirm succeeded | `zb_partner_approve` not installed or bypassed with sudo |

### `test_insufficient_stock_confirm_blocked_when_warning_off`

| Assertion | Check |
|-----------|-------|
| Confirm succeeded | Setting **Hide Check Availability Warning** = True in Custom Common Settings |

### `test_cancel_picking_requires_note_and_clears_reserve`

| Assertion | Check |
|-----------|-------|
| Cancel without error | Note validation removed from `custom_stock` |

---

## Decision tree (quick)

```text
Test failed
    │
    ├─ ERROR: setUpClass ──► DB / accounts / schema (see top table)
    │
    ├─ Confirm tests ──► custom_sale, zb_partner_approve, shop_id, reserve fields
    │
    ├─ Delivery / invoice ──► custom_stock create_invoice, qty_done, wizards
    │
    ├─ Partial / backorder ──► stock.backorder.confirmation inherit, reserve math
    │
    ├─ Return / credit ──► return group, wizard type All Product, create_invoice refund type
    │
    ├─ Journal ──► category valuation real-time, STJ journal, anglo-saxon
    │
    └─ Reserve ──► order_reserve_stock, act_available_stock, check availability
```

---

## Which code files to inspect

| Topic | Primary file(s) |
|-------|-----------------|
| SO confirm + reserve | `custom_sale/models/inherited_sale_order_inherit_custom_sale.py` |
| Auto invoice / backorder | `custom_stock/models/inherited_stock_picking_auto_bill_and_invoice.py` |
| Return permissions | `custom_stock/models/inherited_stock_move_inherit_custom_stock.py` |
| Partner approve | `zb_partner_approve/models/sale_order.py` |
| Delivery validate / serial | `stock_barcode_manual_serial/models/stock_picking.py` |
| Valuation / SVL | `stock_account` (standard) + category settings |

---

## Tests pass but production still broken?

The automated suite uses a **simplified test world**. Real issues can still occur — see [gaps-and-blind-spots.md](gaps-and-blind-spots.md).

Common examples:

- Barcode scan delivery path not identical to test validate helper
- Credit limit / approval workflow not tested
- Wrong branch in multi-warehouse setups
- Posted invoice / payment reconciliation differences

Run the **manual checklist** in [sales-workflow-guide.md](sales-workflow-guide.md) on staging when tests pass but users report bugs.
