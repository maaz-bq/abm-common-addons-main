# What Tests Do NOT Cover (Blind Spots)

**Important:** Passing all 29 sales tests means the **core automated path** works. It does **not** guarantee every real-world scenario is safe.

Use this list to know where **manual QA** or **future tests** are still needed.

---

## 1. Test environment vs production

| Test setup | Production reality | Risk |
|------------|-------------------|------|
| Runs as **admin** with extra groups granted | Normal sales officer / warehouse user permissions | Access errors for real users |
| **Untracked** products (no serial/lot) | Serial products via barcode scanner | qty_done, reservation, validate wizards differ |
| Single **branch** (= main stock location) | Many branches, transfers between shops | Wrong location, reserve at wrong shop |
| **Cash** customer, high credit limit | Credit sales, overdue invoices | Credit limit / credit days blocks not tested |
| `hide_check_availability_warning = True` | Setting off in production | Confirm blocked when over-selling |
| `auto_invoice_post = False` | Auto post enabled | Posted invoice / anglo-saxon timing differs |
| Fresh test products & partners | Existing products with long history | Rounding, old quants, deprecated accounts |
| SMS templates may be inactive | Active SMS on confirm/delivery | UserError if mobile missing |

---

## 2. Workflow areas not yet tested

### Sales & approval

- [ ] RSM / AGM / Audit approval steps (`sale_approval_*`, `sales_security`)
- [ ] Accounting clearance before confirm
- [ ] Territory / zone restrictions on customer or salesperson
- [ ] Pricelist change permissions
- [ ] Fastrack cash sale path
- [ ] Mobile API / bridge sales (`zi_team_bridge`, `custom_all_api`)

### Delivery & barcode

- [ ] **Serial** product scan line-by-line (`stock_barcode_manual_serial`)
- [ ] **Package** partial scan
- [ ] Manual untracked transfer wizard (without skip context)
- [ ] Immediate transfer wizard on unassigned pickings
- [ ] Delivery SMS to customer
- [ ] Courier lines on picking
- [ ] Challan no / date fields

### Invoicing & accounting

- [ ] **Posted** invoice (auto_invoice_post = True)
- [ ] Full **anglo-saxon COGS** line amounts (tests check journal exists, not exact accounts)
- [ ] Tax computation / VAT exempt partners
- [ ] Multi-currency SO
- [ ] Invoice credit tenor, shop on invoice lines, project_id
- [ ] Reconciliation with customer payments
- [ ] Multiple invoices per SO accumulation

### Stock & cost

- [ ] **FIFO** category (tests use average + real-time)
- [ ] **Other cost** movement on **outgoing** sale (tests stamp product rate; not full pool math — see `product_cost_flow_tests` for inbound)
- [ ] Negative stock blocking (`stock_no_negative`)
- [ ] Deliver from insufficient reserved qty (over-delivery attempt)
- [ ] Inter-warehouse transfers before delivery

### Returns

- [ ] Return using **barcode scan** mode (type = Barcode) on wizard
- [ ] Return without refund (`to_refund = False`)
- [ ] Return after partial invoice across multiple pickings
- [ ] Return reason reporting fields

### Reservation

- [ ] Reserve across **different branches** for same product
- [ ] Manufacturing route on SO line (MTO / manufacture)
- [ ] Concurrent confirm of two SOs racing for last stock (timing)
- [ ] Reserve stock list SQL view / reports

---

## 3. Issues that can pass tests but fail in production

| Symptom in production | Why tests still pass |
|-----------------------|----------------------|
| Warehouse user cannot return | Tests grant return group to admin |
| Barcode delivery fails | Tests set qty_done directly, skip scanner UI |
| Confirm OK but deliver fails for serial | Tests use untracked products |
| Invoice amounts wrong with tax | Tests don't assert tax lines |
| COGS wrong account | Tests only check journal balance exists |
| Credit customer blocked | Tests use cash + high limit |
| SO confirm OK with unapproved partner for admin | Some flows use sudo; guard test uses draft partner explicitly |
| Reserve shows wrong in report | Tests check fields, not SQL report views |
| Performance slow on large SO | Tests use 1–2 lines only |

---

## 4. Data conditions tests assume

Before trusting a **pass** on your database, ensure:

| Assumption | Verify |
|------------|--------|
| Company has usable **stock valuation** accounts | Product category AVCO + real-time |
| **STJ** stock journal exists | Accounting → Journals |
| `custom.common.settings` records exist or can be created | Settings UI |
| Partner create works | Schema up to date (e.g. `customer_visit_plan`) |
| At least one warehouse / internal location | Inventory configuration |

---

## 5. Recommended manual scenarios (not automated)

Run on **staging** periodically:

1. **Serial product** — full SO → barcode deliver → partial return with scan.
2. **Credit customer** over limit — confirm should block with clear message.
3. **Two branches** — stock in Branch A, SO on Branch B — confirm/deliver behaviour.
4. **Approval workflow** — draft → RSM → AGM → confirm (if installed).
5. **Auto post invoice** — enable setting, deliver, check posted invoice + COGS.
6. **Service + product** — two deliveries; ensure service not duplicated on second invoice.
7. **Cancel delivery** without note — must fail; with note — reserve cleared.

---

## 6. Related test suites

| Module | Covers |
|--------|--------|
| `product_cost_flow_tests` | Purchase receipt, other cost, MO, conversion — **not sales** |
| `stock_barcode_manual_serial/tests` | Barcode scan, reservation — **not full SO flow** |
| `sale_approval_agm/tests` | Approval rules — **not delivery/invoice** |

Run sales + cost + barcode suites together before major releases:

```bash
--test-tags=sale_flow,product_cost_flow
```

---

## 7. Future additions to `abm_test_suite`

Planned packages under `tests/`:

| Package | Tag | Priority scenarios |
|---------|-----|-------------------|
| `tests/purchase/` | `purchase_flow` | PO confirm, receipt, bill, return |
| `tests/mrp/` | `mrp_flow` | MO confirm, consume, produce, cost |
| Sales extensions | `sale_flow` | Serial delivery, credit limit, posted invoice |

When adding tests, update this document and [test-scenarios.md](test-scenarios.md).

---

## Summary

| Tests pass | You can be confident about… |
|------------|----------------------------|
| ✅ | Core confirm → deliver → invoice → return on untracked product, single branch, admin path |
| ⚠️ Still verify manually | Barcode, serial, credit, approval, taxes, multi-branch, permissions |
| ❌ Not covered yet | Purchase, MRP, API sales, reports |

**Rule of thumb:** Treat green tests as necessary but not sufficient. Use the manual list in section 5 before production deploys that touch sales or stock.
