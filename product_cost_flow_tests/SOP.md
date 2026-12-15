# Product Cost Flow — SOP & Test Guide

User-facing guide for the `product_cost_flow_tests` module. Use this when
running the suite, interpreting failures, or checking a live PO / conversion /
MO against the same rules the tests encode.

---

## 1. What this module is for

It regression-tests how **product cost** and **other cost** move through:

| Flow | When it runs in business |
|------|--------------------------|
| Purchase receipt (full / partial) | Validate an incoming PO transfer |
| Apply Cost | PO → Cost Distribution → **Apply Cost** |
| Material conversion | Single-line material conversion FG in |
| Manufacturing order | MO produce / `_cal_price` |
| Pure formulas | Math / engine helpers (no stock needed) |

**Core idea**

- `standard_price` = average product cost (AVCO from PO price or FG `cost_price`).
- `other_cost` = average **landed / other** cost per unit on the product.
- Quants store `other_cost_rate` (should match product after engine updates).
- **Other-cost money** in warehouse ≈ `sum(quant.other_cost_rate × qty)`.

Receipts that do **not** yet have Apply Cost must **dilute** `other_cost`
(incoming other-cost = 0). Apply Cost then **adds** the new landed amount onto
that pool. If dilution is skipped, inventory other-cost is **overstated**.

---

## 2. How to run the tests

Addons path must include `abm-common-addons-wt4`. Example (DB `ael_prod_other_cost`,
config `confs/odoo-13_ael4.conf`):

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  --config=/odoo/confs/odoo-13_ael4.conf \
  -d ael_prod_other_cost \
  -i product_cost_flow_tests \
  --test-enable --stop-after-init \
  --test-tags=product_cost_flow \
  --http-port=18014
```

- First install: `-i product_cost_flow_tests`.
- Already installed: omit `-i`, or use `-u product_cost_flow_tests` after code changes.
- Use a free `--http-port` if 8014 is already taken.
- Tag filter: `--test-tags=product_cost_flow` (all suites below).

**Pass signal:** log lines like `Ran N tests` with **no**
`Module product_cost_flow_tests: X failures, Y errors`.

**Standalone math only** (no DB):

```bash
cd /odoo/custom/13.0/abm-common-addons-wt4/product_cost_flow_tests
# Formulas live in tests/test_formulas.py — Odoo-tagged classes need a DB;
# worked numbers are in §4 below.
```

---

## 3. Master formulas (use these on live data)

All rates are typically stored at **3 decimal places** (`round3`).

### 3.1 Weighted average other-cost

```
new_rate = (old_rate × old_qty + added_total) / (old_qty + added_qty)
```

| Situation | `added_total` |
|-----------|----------------|
| PO receipt (before Apply) | **0** |
| Material conversion / MO FG in (usual) | `move.other_cost` (often **0**) |
| Apply Cost | See §3.2 |

### 3.2 Apply Cost

After receipt dilution, quants already hold the diluted pool:

```
pool     = Σ (quant.other_cost_rate × quant.quantity)   # internal, qty > 0
qty      = Σ quant.quantity
new_rate = (pool + latest_other_cost) / qty
```

Equivalent after a clean dilution with rate `diluted` on all qty:

```
new_rate = diluted + (latest_other_cost / qty_after)
```

### 3.3 Standard price (AVCO)

```
new_std = (old_std × old_qty + incoming_unit × incoming_qty) / (old_qty + incoming_qty)
```

- Purchase: `incoming_unit` = PO line `price_unit`.
- Conversion / MO: `incoming_unit` = FG `cost_price` / finished `price_unit`
  (RM **other_cost is usually folded into this unit**, not into FG `other_cost`).

### 3.4 FG unit cost from raw materials (conversion)

```
cost_price = Σ ((RM.standard_price + RM.other_cost) × RM.qty) / FG.qty
```

RM other-cost goes into **cost_price → standard_price**, not into FG `other_cost`.

### 3.5 Sanity check — other-cost pool

After receipt / conversion **without** Apply:

```
pool ≈ old_other_cost × qty_before
```

(Incoming contributed 0; only rounding noise from 3dp rates.)

If instead `pool ≈ old_other_cost × qty_after`, dilution was **skipped** and
inventory is overstated by about `old_other_cost × incoming_qty`.

---

## 4. Direct calculation examples

Use these as a calculator template. Plug in your live numbers the same way.

### 4.1 Purchase receipt — dilute other_cost (incoming = 0)

**Given**

| Item | Value |
|------|------:|
| On-hand before receipt | 100 |
| Product `other_cost` before | 40.000 |
| Receive qty | 50 |
| PO unit price | 120.000 |
| Product `standard_price` before | 100.000 |

**Other-cost (dilution)**

```
new_other_cost = (old_rate × old_qty + 0) / (old_qty + receive_qty)
               = (40 × 100 + 0) / (100 + 50)
               = 4000 / 150
               = 26.666… → store as 26.667 (3 dp)
```

**Other-cost pool (money)**

```
pool_before = 40 × 100 = 4000
pool_after  ≈ 26.667 × 150 = 4000.05   (tiny 3dp rounding noise; ≈ 4000)
```

**Standard price (AVCO)**

```
new_std = (100 × 100 + 120 × 50) / 150
        = (10000 + 6000) / 150
        = 16000 / 150
        = 106.666… ≈ 106.67
```

**Expect after validate:** `other_cost ≈ 26.667`, `standard_price ≈ 106.67`, on-hand = 150.

---

### 4.2 Same receipt — what “wrong” looks like (no dilution)

If the system kept `other_cost = 40` on all 150 units:

```
wrong_pool     = 40 × 150 = 6000
correct_pool   = 4000
overstatement  = 2000 = 40 × 50   (old rate × new qty)
```

Inventory other-cost is overstated by the full old rate on every new kilo.

---

### 4.3 Apply Cost after the receipt in §4.1

**Given (after healthy dilution)**

| Item | Value |
|------|------:|
| Qty after receipt | 150 |
| Diluted `other_cost` | 26.667 |
| `latest_other_cost` on PO line (landed total) | 3000 |

**Formula**

```
new_other_cost = (diluted × qty_after + latest) / qty_after
               = (26.667 × 150 + 3000) / 150
               = (4000.05 + 3000) / 150
               = 7000.05 / 150
               = 46.667
```

Same via pool:

```
pool     = Σ (rate × qty) ≈ 4000.05
new_rate = (4000.05 + 3000) / 150 = 46.667
```

Shortcut when every quant is already at `diluted`:

```
new_rate = diluted + latest / qty_after
         = 26.667 + 3000/150
         = 26.667 + 20
         = 46.667
```

**Move stamp (per received unit on that PO):**

```
move.other_cost ≈ latest / PO_demand_qty = 3000 / 50 = 60.000
```

**Expect:** `other_cost = 46.667`, `standard_price` still ≈ 106.67 (Apply does not change AVCO).

---

### 4.4 Large live-style numbers (from formula tests)

**Receipt dilution only**

| Item | Value |
|------|------:|
| Qty before | 168409.55 |
| `other_cost` before | 47.640 |
| Receive | 3000 |

```
new_oc = (47.640 × 168409.55 + 0) / (168409.55 + 3000)
       = 8025022.962 / 171409.55
       = 46.806   (3 dp)
```

**Then Apply with latest = 3,148,978.05**

```
qty_after = 171409.55
new_oc    = 46.806 + 3148978.05 / 171409.55
          = 46.806 + 18.371…
          ≈ 65.177   (3 dp; exact from (pool + latest) / qty)
```

Or from undiluted pool (new qty still at rate 0 before product write):

```
pool   = 47.640 × 168409.55
new_oc = (pool + 3148978.05) / 171409.55
```

(Both paths match when new quants contributed 0 to the pool.)

---

### 4.5 Partial receipt — two steps

**Start:** qty 100, `other_cost` 50.000. PO for 40 units.

**Step 1 — receive 15**

```
oc1 = (50 × 100 + 0) / (100 + 15) = 5000 / 115 = 43.478
qty = 115
pool ≈ 5000
```

**Step 2 — receive remaining 25**

```
oc2 = (43.478 × 115 + 0) / (115 + 25) = 5000 / 140 = 35.714
qty = 140
pool ≈ 5000   (still; no Apply yet)
```

---

### 4.6 Material conversion — FG in

**RM → FG unit cost (cost_price)**

| RM | std | other_cost | qty |
|----|----:|----------:|----:|
| Line | 100 | 20 | 5 |

FG qty = 10

```
cost_price = ((100 + 20) × 5) / 10 = 600 / 10 = 60.00
```

That **60** drives FG `standard_price` via AVCO. It does **not** go into FG `other_cost`.

**FG other_cost dilution** (existing FG stock 20 @ OC 10; produce 10; move OC = 0)

```
new_fg_oc = (10 × 20 + 0) / (20 + 10) = 200 / 30 = 6.667
```

**FG standard_price AVCO** (stock 100 @ 100; FG in 50 @ cost_price 80)

```
new_std = (100 × 100 + 80 × 50) / 150 = 14000 / 150 = 93.333…
```

---

### 4.7 Manufacturing order — same split

**RM other-cost money into finished price_unit**

```
raw_oc_total     = RM.other_cost × RM.qty_consumed = 5 × 10 = 50
per_unit_in_price = raw_oc_total / FG.qty_done     = 50 / 10 = 5.00
```

→ added into finished move **price_unit** (AVCO), not into FG `other_cost`.

**FG other_cost** (stock 100 @ 20; produce 10; finished move OC = 0)

```
new_fg_oc = (20 × 100 + 0) / 110 = 2000 / 110 = 18.182
```

---

### 4.8 Cheat sheet (copy/paste)

```
# Receipt / conversion / MO (no landed apply on this move)
new_oc  = (old_oc * qty_before + 0) / (qty_before + qty_in)

# Apply Cost
new_oc  = (pool + latest_other_cost) / qty_after
# pool  = sum(quant.other_cost_rate * quant.quantity)

# AVCO standard_price
new_std = (old_std * qty_before + unit_price * qty_in) / (qty_before + qty_in)

# Conversion FG cost_price from RMs
cost_price = sum( (rm_std + rm_oc) * rm_qty ) / fg_qty

# Overstatement if dilution skipped
extra = old_oc * qty_in
```

---

## 5. What each test does

### A. `test_formulas.py` — pure math + engine helpers

| Test | What it checks | Example / expectation |
|------|----------------|------------------------|
| `test_receipt_dilution_incoming_zero` | Receipt dilution math | 47.640 on 168409.55 + 3000 @ 0 → **46.806** |
| `test_apply_on_diluted_pool` | Apply after dilution | `diluted + latest/qty` |
| `test_apply_undiluted_quant_pool` | Apply using quant pool (new qty @ 0) | `(old_pool + latest) / qty_after` |
| `test_fg_cost_includes_rm_other_cost` | RM OC in FG unit | (100+20)×5 / 10 = **60.00** |
| `test_avco` | AVCO standard_price | ~**179.659** for sample numbers |
| `test_undiluted_overstates_inventory` | Shows overstatement if rate not diluted | Extra money = `old_oc × fg_qty` |
| `test_weighted_avg_matches_engine` | `stock.picking._weighted_avg_other_cost` = formula | 46.806 |
| `test_average_other_cost_mo_path_keeps_incoming_total` | No PO on picking → use incoming total | (10×100+500)/200 = **7.5** |
| `test_average_other_cost_po_path_forces_zero_added` | PO picking → force added_total=0 | Even if caller passes huge OC |

**Normal:** All pass.  
**If wrong:** Engine helpers in `custom_stock` diverged from the documented formulas.

---

### B. `test_purchase_receipt.py` — full PO receipt

| Test | Scenario | Expect |
|------|----------|--------|
| `test_receipt_dilutes_existing_other_cost_incoming_at_zero` | Stock 100 @ OC 40; receive 50 @ price 120 | OC → `(40×100)/150` ≈ **26.667**; std → `(100×100+120×50)/150`; pool ≈ **4000** |
| `test_receipt_with_zero_prior_other_cost_stays_zero` | No prior OC; receive 20 @ 55 | OC stays **0**; std = **55** |
| `test_receipt_move_other_cost_matches_diluted_product` | After receipt | Done move `other_cost` = diluted product rate |

**Business meaning:** Validating a receipt must lower average other-cost when new
qty arrives with no Apply yet. `standard_price` still follows AVCO from PO price.

---

### C. `test_partial_purchase_receipt.py` — backorder

| Test | Scenario | Expect |
|------|----------|--------|
| `test_two_step_receipt_dilutes_stepwise` | 100 @ OC 50; PO 40; receive 15 then 25 | After 1st: OC on 115; after 2nd: OC on 140; pool still ≈ **5000** |

**Business meaning:** Each partial validate dilutes again with incoming OC = 0.
No Apply → total other-cost money must not grow.

---

### D. `test_other_cost_apply.py` — Apply Cost

| Test | Scenario | Expect |
|------|----------|--------|
| `test_apply_after_receipt_uses_quant_pool_plus_latest` | Dilute, then Apply `latest=3000` on qty 150 | OC → round3`(diluted×150+3000)/150`; PO `is_other_cost_apply`; move OC ≈ `3000/50` |
| `test_apply_preserves_standard_price` | Apply after receipt | `standard_price` **unchanged** by Apply |

**Business meaning:** Apply Cost is the step that **adds** landed cost money.
Receipt alone must not stamp the old product other-cost onto new qty as if paid.

---

### E. `test_material_conversion.py` — FG from conversion

| Test | Scenario | Expect |
|------|----------|--------|
| `test_fg_with_existing_other_cost_dilutes_when_move_other_cost_zero` | FG 1000 @ 47.640; convert in 200 @ cost_price 90 | OC → `(47.640×1000)/1200`; pool ≈ old money |
| `test_fg_cost_price_drives_standard_price_avco` | FG in at 80 into stock @ 100 | std → AVCO **~93.33** |
| `test_rm_other_cost_folded_into_fg_unit_not_into_fg_other_cost_field` | RM OC in cost_price 60; FG OC dilutes only | FG `other_cost` diluted with **0** incoming OC |

**Business meaning:** Conversion puts RM value (incl. RM other-cost) into FG
**unit cost**. FG `other_cost` only averages existing FG other-cost with the
incoming move’s other-cost (usually 0).

---

### F. `test_manufacturing_order.py` — MO

| Test | Scenario | Expect |
|------|----------|--------|
| `test_cal_price_averages_fg_other_cost_with_move_other_cost` | `_average_other_cost` like `_cal_price` | Dilute FG OC when finished move OC = 0 |
| `test_mo_produce_dilutes_fg_other_cost` | Confirm/produce MO | Prefer diluted FG OC; else pool must not exceed undiluted overstatement |
| `test_mo_raw_other_cost_folded_into_price_unit_not_double_counted_as_fg_oc` | RM OC money → price_unit | Per-unit in price; FG OC still dilutes with 0 |

**Business meaning:** Same split as conversion — RM other-cost into finished
**price**, FG field `other_cost` averaged separately.

---

## 6. What “normal” looks like on a live PO

Example: on-hand 1000 kg, `other_cost` 47.640; receive 200 kg; no Apply yet.

| Check | Healthy | Broken |
|-------|---------|--------|
| Product `other_cost` | ≈ `(47.640×1000)/1200` = **39.700** | Still **47.640** |
| New quant `other_cost_rate` | Same diluted rate (or 0 until set, then product rate) | New qty still at **47.640** without dilution |
| Other-cost pool | ≈ `47.640×1000` | ≈ `47.640×1200` (overstated by ~9530) |
| `standard_price` | AVCO with PO price | Unrelated jump from other-cost |

After **Apply Cost** with `latest_other_cost` = L:

| Check | Healthy |
|-------|---------|
| Product `other_cost` | `(pool + L) / qty_after` (3 dp) |
| `standard_price` | Same as after receipt |
| PO flag | `is_other_cost_apply` = True |

---

## 7. If something is wrong — how to investigate

### 7.1 Test run failures

1. Open the test log (`--logfile=...` or server log).
2. Find `ERROR:` / `FAIL:` for `product_cost_flow_tests`.
3. Read the **last** exception (often `AssertionError` or `UserError`).
4. Map the test name to §5 — that tells you which formula broke.

| Symptom | Likely cause |
|---------|----------------|
| `other_cost` still old rate after receipt | Dilution in `stock.move._action_done` not running / skipped |
| Pool = old_rate × qty_after | New quants inherited old rate; Apply/receipt averaging wrong |
| Apply unbalanced journal / STJ missing | Accounting setup; tests create/reuse `STJ` + valuation account |
| `latest_other_cost` sum = 0 in Apply | Distribution not written on PO line (UI: run Cost Distribution first) |
| Partner must be approved | `zb_partner_approve` — vendor not Approved |
| Cannot create account without report config | Don’t create COA in tests/live without report lines; reuse accounts |
| Incoming qty_done ignored | Manual serial module blocks create-with-qty_done; set qty on assign lines |
| Deprecated account on auto-bill | Product/category expense account deprecated |

### 7.2 Live product check (SQL / UI)

On the product:

1. Note `standard_price`, `other_cost`, on-hand qty.
2. List internal quants: qty and `other_cost_rate`.
3. Compute `pool = Σ rate × qty` and compare to `other_cost × on_hand`.
4. After a receipt without Apply, recompute expected diluted rate (§3.1 / §4.1 with added_total=0).
5. After Apply, recompute with `latest_other_cost` from the PO line (§4.3).

### 7.3 Which code owns which step

| Step | Module / area |
|------|----------------|
| PO receipt dilution | `custom_stock` → `stock.move` `_action_done` |
| Weighted / average helpers | `custom_stock` → `stock.picking` `_weighted_avg_other_cost`, `_average_other_cost`, `_set_product_other_cost` |
| Apply Cost | `custom_purchase_order_lc` → `purchase.order` `action_cost_apply` |
| New quant default rate | `custom_product_common` (new quants should not silently copy inflated rates) |
| Material conversion FG OC | `custom_manufacture_order` → `single_line_mo2` |
| MO `_cal_price` OC | `custom_manufacture_order` → manufacture order inherit |

---

## 8. Quick decision tree

```
Receipt validated, no Apply yet
        │
        ├─ other_cost dropped toward 0 with more qty? ── yes ── OK (dilution)
        │
        └─ other_cost unchanged / pool grew with qty? ── NO ── fix receipt dilution
                                                              before trusting Apply

Apply Cost pressed
        │
        ├─ other_cost rose by about latest/qty? ── yes ── OK
        ├─ standard_price unchanged? ── yes ── OK
        └─ journal / STJ / valuation errors? ── fix accounts, then re-Apply on test PO
```

---

## 9. File map

```
product_cost_flow_tests/
  __manifest__.py
  SOP.md                          ← this guide
  tests/
    common.py                     ← fixtures: product, seed stock, PO receive, Apply prep
    test_formulas.py
    test_purchase_receipt.py
    test_partial_purchase_receipt.py
    test_other_cost_apply.py
    test_material_conversion.py
    test_manufacturing_order.py
```

When you change cost logic in `custom_stock` / `custom_purchase_order_lc` /
`custom_manufacture_order`, re-run `--test-tags=product_cost_flow` and update
this SOP if a formula or business rule intentionally changes.
