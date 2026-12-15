# Sales Workflow Guide — What Happens & What Tests Guard

This guide explains the **ABM sales path** the way users experience it in Odoo, and what the automated tests check at each step.

---

## The big picture

```text
Create Sale Order
       │
       ▼
Confirm SO  ──────────► Reserve stock (custom)
       │                 Picking created (branch location)
       │                 SO state → Done (custom)
       ▼
Delivery (Validate picking)
       │
       ├──► Stock reduced (quants, SVL)
       ├──► Auto draft invoice (custom)
       ├──► Reserve qty reduced on SO line
       └──► Stock journal entry (real-time valuation)
       ▼
(Optional) Return from customer
       │
       ├──► Credit note draft (out_refund)
       ├──► Stock restored
       └──► qty_delivered reduced
```

The tests simulate this path in the database **without using the UI**. Each step has assertions (automatic checks) on numbers, documents, and flags.

---

## Step 1 — Create & confirm sale order

### What happens in ABM (live system)

1. User creates a quotation / sale order with customer, branch (`shop_id`), and product lines.
2. Customer must be **Approved** (`zb_partner_approve`) or confirm is blocked.
3. On **Confirm**:
   - A **delivery order** (outgoing picking) is created.
   - Picking source location = SO **branch** (`shop_id`), not always the main warehouse.
   - **`order_reserve_stock`** is set on each storable line (= ordered qty).
   - **`is_reserved_stock`** = True on the SO.
   - SO **state** becomes **Done** (custom — locked immediately after confirm).
   - Line fields **`cost_price`**, **`other_cost_price`**, **`cost_rate`** are saved from the product.
   - Stock may be **reserved on quants** when the picking is assigned.

### What tests check

| Check | Healthy result |
|-------|----------------|
| Picking exists after confirm | At least one outgoing picking |
| Branch location | `picking.location_id` = SO `shop_id` |
| Reserve flag | `is_reserved_stock = True` |
| Reserve qty | `order_reserve_stock` = ordered qty |
| SO state | `state = done` |
| Cost snapshot | `cost_rate` = standard_price + other_cost |
| Quant reservation | `reserved_quantity` on quants ≈ ordered qty (when stock exists) |

---

## Step 2 — Full delivery

### What happens in ABM

1. User opens the delivery order, sets **Done** quantities, validates.
2. On successful validate:
   - Physical stock goes down at the branch.
   - **`qty_delivered`** on the SO line increases.
   - A **draft customer invoice** is created automatically (`custom_stock.create_invoice`).
   - Invoice quantity = **quantity done** on that delivery (not full SO qty if partial).
   - **`order_reserve_stock`** is reduced by delivered qty (or zeroed on no-backorder).
   - Outgoing move gets **`price_unit`** = product `standard_price`, **`other_cost`** = product `other_cost`.
   - With **real-time valuation**: stock valuation layer (SVL) and **journal entry** (type = Entry) linked to picking.

### What tests check

| Check | Healthy result |
|-------|----------------|
| Auto invoice | Draft `out_invoice` linked to picking |
| Invoice qty | Matches qty delivered on that picking |
| Stock | On-hand at branch reduced correctly |
| Reserve | `order_reserve_stock` → 0 after full delivery |
| Move cost | `price_unit` / `other_cost` match product |
| SVL | Negative qty layer on outgoing move |
| Discount on invoice | `price_unit` and `discount` copied from SO line |

---

## Step 3 — Partial delivery & backorder

### What happens in ABM

Example: SO for 10 units, user delivers 4 and chooses **Create backorder**.

1. First picking validates with qty_done = 4.
2. Auto invoice for **4 units**.
3. `order_reserve_stock` becomes **6** (10 − 4).
4. Second picking is created for remaining **6**.
5. When second picking validates, another invoice can be created for the rest.

If user chooses **No backorder** instead:

- Only delivered qty is invoiced.
- Undelivered qty is cancelled.
- **`order_reserve_stock`** is set to **0** on all lines (custom path).

### What tests check

| Scenario | Healthy result |
|----------|----------------|
| Partial + backorder | 2 pickings; first invoice qty = partial; reserve = remainder |
| Complete backorder | Total delivered = SO qty; reserve = 0; stock = 0 |
| Partial + no backorder | Delivered = partial only; reserve = 0; invoice = partial qty |

---

## Step 4 — Sale return

### What happens in ABM

1. From a **done** delivery, user creates **Return** (needs **Sales Return** permission).
2. Return wizard: use **All Product** mode (barcode mode clears lines in custom code).
3. Return picking validates (incoming from customer).
4. Auto **credit note** draft (`out_refund`) is created.
5. **`qty_delivered`** on SO line goes down.
6. Stock at branch increases again.

### What tests check

| Check | Healthy result |
|-------|----------------|
| Credit note | Draft `out_refund` linked to return picking |
| Credit qty | Matches returned qty |
| qty_delivered | Original delivered − returned |
| Stock | On-hand increased by returned qty |

---

## Step 5 — Service products

### What happens in ABM

| Order type | Behaviour |
|------------|-----------|
| **Service only** | No picking. Invoice created on SO confirm. |
| **Product + service** | Picking for product. On **first** delivery validate, service line is added to the same invoice once (`is_service_invoice` flag). |

### What tests check

- Service-only → invoice on confirm, no picking.
- Mixed → both product and service on delivery invoice.
- Line with qty_done = 0 → not on invoice.

---

## Step 6 — Reserve stock logic (custom)

ABM tracks **logical reservation** separately from Odoo stock reservation:

| Field | Meaning |
|-------|---------|
| `order_reserve_stock` | Qty reserved for this SO line (business reserve) |
| `available_stock` | On-hand at branch |
| `act_available_stock` | On-hand minus other SOs' `order_reserve_stock` at same branch |

Users can **Unreserve** and **Reserve** again manually. Confirm always sets initial reserve.

### What tests check

- Unreserve clears `order_reserve_stock`.
- Two SOs at same branch: second SO's `act_available_stock` reflects first SO's reserve.
- Manual reserve fails when `act_available_stock` is insufficient.
- Cancel SO clears reserve (picking cancel needs **Note** in ABM).
- Partial delivery reduces `order_reserve_stock`.

---

## Step 7 — Accounting / journal entries

With **average cost** + **real-time valuation** + **anglo-saxon**:

- Delivery creates a **stock journal** (account.move, type = Entry, linked to picking).
- Return creates a reversal-style stock journal.
- Customer invoice links to **sale order line** via `sale_line_ids`.

Tests verify journal exists and debits = credits. They do **not** verify every account code against your full chart — see [gaps-and-blind-spots.md](gaps-and-blind-spots.md).

---

## Guard rails (things that should block bad actions)

| Rule | Module | Test |
|------|--------|------|
| Unapproved customer cannot confirm SO | `zb_partner_approve` | ✅ |
| Confirm blocked when qty > stock (if setting off) | `custom_sale` + settings | ✅ |
| Picking cancel requires Note | `custom_stock` | ✅ |
| Return requires Sales Return group | `custom_common_settings` | ✅ (tests grant group to admin) |

---

## Manual testing checklist (mirror the automated tests)

Use this on a **test database** after code changes:

1. **Confirm SO** — picking created? branch correct? reserve qty set?
2. **Deliver full qty** — invoice draft? stock down? reserve cleared?
3. **Deliver partial + backorder** — two pickings? invoice for partial only?
4. **Return partial** — credit note? stock back? qty_delivered reduced?
5. **Service-only SO** — invoice on confirm, no delivery?
6. **Unapproved customer** — confirm blocked with clear message?

If automated tests pass but manual check fails, see [gaps-and-blind-spots.md](gaps-and-blind-spots.md) — you may have hit a scenario not yet in the suite.
