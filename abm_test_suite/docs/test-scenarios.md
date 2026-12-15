# Sales Test Scenarios — Full Catalog

All **29** automated scenarios. Use this to map a failing test name to business meaning, or to plan manual QA.

**Legend**

- **Given** — starting data
- **When** — action performed
- **Expect** — what must be true after

---

## A. Sale order confirm (`test_sale_order_confirm.py`)

### A1 — `test_confirm_creates_picking_and_reserves_stock`

| | |
|--|--|
| **Given** | Product with stock 20; SO line qty 10 |
| **When** | Confirm SO |
| **Expect** | Picking created; `is_reserved_stock=True`; `order_reserve_stock=10`; SO `state=done` |

### A2 — `test_confirm_sets_branch_location_on_picking`

| | |
|--|--|
| **Given** | SO with `shop_id` = branch location |
| **When** | Confirm SO |
| **Expect** | Picking and move `location_id` = branch (not wrong warehouse) |

### A3 — `test_confirm_stamps_cost_fields_on_lines`

| | |
|--|--|
| **Given** | Product std=100, other_cost=25 |
| **When** | Confirm SO |
| **Expect** | Line `cost_price=100`, `other_cost_price=25`, `cost_rate=125` |

### A4 — `test_confirm_reserves_quants_when_stock_available`

| | |
|--|--|
| **Given** | Stock 8; SO qty 5 |
| **When** | Confirm + assign picking |
| **Expect** | Quant `reserved_quantity` ≈ 5 at branch |

---

## B. Full delivery (`test_sale_full_delivery.py`)

### B1 — `test_full_delivery_creates_invoice_and_clears_reserve`

| | |
|--|--|
| **Given** | Stock 10; SO qty 10 @ price 150 |
| **When** | Validate delivery for 10 |
| **Expect** | Draft invoice qty 10; `qty_delivered=10`; `order_reserve_stock=0`; stock=0 |

### B2 — `test_delivery_stamps_move_cost_from_product`

| | |
|--|--|
| **Given** | Product std=90, other_cost=15; deliver 5 |
| **When** | Validate delivery |
| **Expect** | Move `price_unit=90`, `other_cost=15` |

### B3 — `test_full_delivery_creates_stock_valuation_layer`

| | |
|--|--|
| **Given** | AVCO real-time product; stock 4 @ 100 |
| **When** | Deliver 4 |
| **Expect** | SVL exists on move; qty ≈ −4 |

### B4 — `test_invoice_line_amounts_with_discount`

| | |
|--|--|
| **Given** | SO line price 200, discount 10%; deliver 2 |
| **When** | Validate delivery |
| **Expect** | Invoice line price=200, discount=10%, qty=2 |

### B5 — `test_multi_product_delivery_invoice_lines`

| | |
|--|--|
| **Given** | SO with 2 products; stock for both |
| **When** | Deliver both fully |
| **Expect** | One invoice with 2 product lines |

---

## C. Partial delivery (`test_sale_partial_delivery.py`)

### C1 — `test_partial_delivery_with_backorder`

| | |
|--|--|
| **Given** | Stock 10; SO qty 10 |
| **When** | Deliver 4, create backorder |
| **Expect** | Invoice qty 4; `qty_delivered=4`; `order_reserve_stock=6`; 2 pickings; backorder qty 6 |

### C2 — `test_second_partial_completes_delivery`

| | |
|--|--|
| **Given** | After C1-style first delivery of 4 |
| **When** | Deliver remaining 6 on backorder |
| **Expect** | `qty_delivered=10`; reserve=0; stock=0 |

### C3 — `test_partial_no_backorder_clears_reserve`

| | |
|--|--|
| **Given** | Stock 10; SO qty 10 |
| **When** | Deliver 4, **no backorder** |
| **Expect** | `qty_delivered=4`; `order_reserve_stock=0`; invoice qty 4 |

---

## D. Sale return (`test_sale_return.py`)

### D1 — `test_full_return_creates_credit_note_and_restores_stock`

| | |
|--|--|
| **Given** | Delivered 10; stock now 0 |
| **When** | Return 10, validate return picking |
| **Expect** | Credit note (`out_refund`) qty 10; `qty_delivered=0`; stock=10 |

### D2 — `test_partial_return`

| | |
|--|--|
| **Given** | Delivered 10 |
| **When** | Return 3 |
| **Expect** | Credit note qty 3; `qty_delivered=7`; stock=3 |

---

## E. Journal entries (`test_sale_journal_entries.py`)

### E1 — `test_delivery_creates_stock_journal_entry`

| | |
|--|--|
| **Given** | Real-time valuation product; deliver 5 |
| **When** | Validate delivery |
| **Expect** | `account.move` type=entry on picking; debits = credits |

### E2 — `test_return_creates_stock_journal_entry`

| | |
|--|--|
| **Given** | Deliver then return 2 |
| **When** | Validate return |
| **Expect** | Stock journal on return picking |

### E3 — `test_invoice_links_to_sale_line`

| | |
|--|--|
| **Given** | Normal delivery |
| **When** | Validate |
| **Expect** | Invoice line linked to SO line via `sale_line_ids` |

---

## F. Reserve stock (`test_sale_reserve_stock.py`)

### F1 — `test_unreserve_clears_order_reserve_stock`

| | |
|--|--|
| **Given** | Confirmed SO with reserve |
| **When** | `action_unreserve_stock()` |
| **Expect** | `is_reserved_stock=False`; `order_reserve_stock=0` |

### F2 — `test_manual_reserve_after_unreserve`

| | |
|--|--|
| **Given** | Unreserved SO |
| **When** | Refresh availability + `action_reserve_stock()` |
| **Expect** | Reserve restored |

### F3 — `test_second_so_reduces_act_available_stock`

| | |
|--|--|
| **Given** | Stock 10; SO1 qty 8 confirmed |
| **When** | Create SO2 qty 5, check availability |
| **Expect** | `available_stock=10`; `act_available_stock=2` |

### F4 — `test_reserve_fails_when_insufficient_act_available`

| | |
|--|--|
| **Given** | Stock 10; SO1 wants 8, SO2 wants 5; both unreserved |
| **When** | Reserve SO1 (8), then try reserve SO2 (5) |
| **Expect** | ValidationError on SO2 (only 2 free) |

### F5 — `test_cancel_so_clears_reserve`

| | |
|--|--|
| **Given** | Confirmed reserved SO |
| **When** | Cancel SO (with picking note) |
| **Expect** | Reserve cleared |

### F6 — `test_partial_delivery_reduces_order_reserve_stock`

| | |
|--|--|
| **Given** | SO qty 10; deliver 4 with backorder |
| **When** | First delivery validates |
| **Expect** | `order_reserve_stock=6` |

---

## G. Service lines (`test_sale_service_lines.py`)

### G1 — `test_service_only_so_auto_invoices_on_confirm`

| | |
|--|--|
| **Given** | SO with service product only |
| **When** | Confirm |
| **Expect** | No picking; draft invoice; `is_service_invoice=True` |

### G2 — `test_mixed_order_service_on_first_delivery_invoice`

| | |
|--|--|
| **Given** | SO with 1 product + 1 service |
| **When** | Deliver product |
| **Expect** | Invoice has both product and service lines |

### G3 — `test_zero_qty_done_line_not_invoiced`

| | |
|--|--|
| **Given** | SO 2 products; deliver only first |
| **When** | Validate (second product qty_done=0) |
| **Expect** | Invoice has first product only |

---

## H. Guard rails (`test_sale_guards.py`)

### H1 — `test_unapproved_partner_cannot_confirm`

| | |
|--|--|
| **Given** | Customer in draft (not approved) |
| **When** | Confirm SO |
| **Expect** | UserError |

### H2 — `test_insufficient_stock_confirm_blocked_when_warning_off`

| | |
|--|--|
| **Given** | Stock 2; SO qty 10; setting **hide_check_availability_warning = False** |
| **When** | Confirm SO |
| **Expect** | ValidationError |

### H3 — `test_cancel_picking_requires_note_and_clears_reserve`

| | |
|--|--|
| **Given** | Confirmed SO with picking |
| **When** | Cancel picking without note → then with note |
| **Expect** | First fails UserError; second succeeds and reserve=0 |

---

## I. Multilevel sale approval (`tests/sale_approval/`)

Run with `--test-tags=sale_approval`.

### I1 — Security contract (`test_security_contract.py`)

| | |
|--|--|
| **Given** | Installed `sale_approval_*`, `sales_security`, zone record rules |
| **When** | Tests load groups, ACL rows, record-rule domains, pipeline states |
| **Expect** | Matrix matches documented ABM approval security (fails on XML drift) |

### I2 — Workflow (`test_workflow_and_access.py`)

| | |
|--|--|
| **Given** | Zoned customer; RSM/AGM users linked to region/cluster |
| **When** | RSM → AGM → Audit approve actions |
| **Expect** | States `draft` → `rsm_approved` → `agm_approved` → `approve1`; wrong role/zone blocked |

### I3 — Visibility and edit access

| | |
|--|--|
| **Given** | Orders in pipeline states |
| **When** | RSM/AGM/support/officer/accounting read or write SO and lines |
| **Expect** | Zone rules, `_user_can_edit_order`, and `write()` guards match policy matrix |

---

## J. GM credit approval (`tests/gm_credit_approval/`)

Run with `--test-tags=gm_credit_approval`. See [approval-and-security-tests-guide.md](approval-and-security-tests-guide.md) for how to run and interpret results.

### J1 — `test_agm_approve_blocked_when_credit_over_limit_without_gm`

| | |
|--|--|
| **Given** | Credit SO over partner limit in `rsm_approved` |
| **When** | Assigned AGM tries manager approve |
| **Expect** | ValidationError; `can_request_credit_approval` true |

### J2 — `test_request_sets_waiting_and_stamps_requester`

| | |
|--|--|
| **Given** | Blocked credit SO |
| **When** | AGM requests credit approval |
| **Expect** | `credit_approval_state=waiting`, request user/date set |

### J3 — `test_gm_approve_unblocks_agm_and_full_pipeline_to_approve1`

| | |
|--|--|
| **Given** | Credit SO through RSM step |
| **When** | AGM request → GM approve → AGM approve → Audit approve |
| **Expect** | Credit approved; SO reaches `approve1` |

### J4 — `test_gm_reject_allows_agm_to_request_again`

| | |
|--|--|
| **Given** | Waiting GM request |
| **When** | GM rejects, then AGM requests again |
| **Expect** | `rejected` then back to `waiting` |

### J5 — GM security and request guards

| | |
|--|--|
| **Given** | Various users and credit states |
| **When** | GM approve without waiting; AGM tries GM approve; wrong AGM requests; within-limit order requests |
| **Expect** | UserError / AccessError as appropriate |

### J6 — `test_within_credit_limit_skips_gm_path`

| | |
|--|--|
| **Given** | Credit SO **under** limit |
| **When** | AGM manager approve |
| **Expect** | Direct `agm_approved`; no GM request flags |

---

## Scenarios not yet automated

See [gaps-and-blind-spots.md](gaps-and-blind-spots.md) for purchase, MRP, serial barcode, credit limit, multi-branch edge cases, and more.
