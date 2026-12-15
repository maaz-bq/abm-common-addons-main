# Stock Barcode Manual Serial — Knowledge Base

**Module:** `stock_barcode_manual_serial`  
**Version:** 13.0.1.0.34  
**Odoo:** 13.0  
**Depends on:** `stock_barcode`, `stock`, `lot_serial_traceability`

> **Package builder & barcode package scan:** For the combined design (Build Package, Generate Package, delivery/internal package scan, product constraints, partial-package rules), see [`PACKAGE_BARCODE_KNOWLEDGE.md`](../PACKAGE_BARCODE_KNOWLEDGE.md) in the parent addons folder.

This document explains what the module does, how each workflow behaves, why it was built this way, and how it interacts with other custom modules.

---

## 1. What problem does this solve?

In standard Odoo, when you press **Check Availability** on a transfer that uses serial numbers, Odoo often **auto-picks** serials and fills `lot_id` on operation lines. Operators using the **Barcode** app then see serials already assigned instead of scanning them one-by-one.

This module adds a setting on each **Operation Type**:

| Setting | Behaviour |
|---------|-----------|
| **Automatic** | Standard Odoo (reserve / assign serials on Check Availability) |
| **Manual** | Empty scan slots in the Barcode app; operator scans each serial |

Supported operation types: **Receipts**, **Internal Transfers**, **Deliveries**.

---

## 2. Beginner’s guide — key concepts

### Operation Type (`stock.picking.type`)

Every warehouse operation (Receive, Internal Transfer, Delivery) has an operation type. This module adds:

**Serial/Lot Assignment** → `Automatic` or `Manual`

When you switch to **Manual**, the module also adjusts related flags (`show_reserved`, `use_create_lots`, `use_existing_lots`) so the Barcode UI and Detailed Operations tab work correctly.

### Move vs move line

- **Stock move** = one product line on a transfer (e.g. “10 × Product A”).
- **Move line (operation line)** = one row under **Detailed Operations** — for serial products, usually **one row per serial**.

### Placeholder lines (scan slots)

In **Manual** mode, after **Check Availability**, the system creates empty operation lines equal to demand quantity. Each line is a “slot” waiting for a serial scan. They live on `move_line_nosuggest_ids` (lines with no reservation quantity yet).

### `qty_done` vs `product_uom_qty`

| Field | Meaning |
|-------|---------|
| `product_uom_qty` | Reserved / expected quantity on the line |
| `qty_done` | Quantity actually processed (scanned or entered) |

In manual serial scan, placeholders typically have `product_uom_qty = 0` until a serial is scanned.

---

## 3. How to enable

1. Go to **Inventory → Configuration → Operation Types**.
2. Open the operation type (e.g. Receipts, Internal Transfers, Deliveries).
3. Set **Serial/Lot Assignment** = **Manual (scan with barcode)**.
4. Upgrade the module after code updates: `-u stock_barcode_manual_serial`
5. Hard-refresh the browser when testing Barcode UI changes.

**Automatic mode** on the same operation type keeps standard Odoo behaviour unchanged.

---

## 4. Operation-type settings (why they differ)

When **Manual** is selected, the module applies these lot/reservation settings:

| Operation | `show_reserved` | `use_create_lots` | `use_existing_lots` | Reason |
|-----------|-----------------|-------------------|---------------------|--------|
| **Receipt** | False | True | True | Scan **new** serial labels; create lots on scan |
| **Internal / Delivery** | False | False | True | Scan **existing** serials from source stock |

When **Automatic** is restored:

| Operation | Notes |
|-----------|--------|
| **Receipt** | `use_create_lots=True`, `use_existing_lots=False` → standard “Assign Serial Numbers” on the move |
| **Internal / Delivery** | Standard reservation behaviour |

**Design reason:** Odoo’s Barcode and form views use these flags to decide whether to show reserved lines, allow typing lot names, or require lot selection. Manual scan needs empty slots and different rules for receipts vs picks.

---

## 5. Workflows (diagrams)

### 5.1 Internal transfer (manual mode, serial product)

```mermaid
flowchart TD
    A[Create internal transfer] --> B[Check Availability]
    B --> C[Skip auto-reserve for serial moves]
    C --> D[Create N empty scan slots<br/>N = demand qty]
    D --> E[Open in Barcode app]
    E --> F[Scan serial from source location]
    F --> G{All slots filled?}
    G -->|No| F
    G -->|Yes| H[Validate]
    H --> I[Transfer done]

    B2[Press Check Availability again<br/>before validate] --> C2[Clear scanned serials]
    C2 --> D
```

**In plain language:**

1. You create a transfer for a serial-tracked product (e.g. qty 3).
2. **Check Availability** does **not** assign serials automatically.
3. You get **3 empty rows** under Detailed Operations (and 3 rows in Barcode).
4. You scan each serial barcode; each scan fills one slot.
5. **Validate** completes the transfer.
6. If you press **Check Availability** again before validating, scans are cleared and empty slots are rebuilt (same as re-starting the scan grid).

---

### 5.2 Delivery from sales order (manual mode, serial product)

```mermaid
flowchart TD
    A[Confirm Sales Order] --> B[Delivery picking created]
    B --> C[moves._action_assign called]
    C --> D[Skip standard assign for<br/>outgoing serial moves]
    D --> E[Empty scan slots = demand]
    E --> F[Barcode: scan serials from source]
    F --> G[Validate]

    H[Check Availability again] --> I[Clear scans + unreserve]
    I --> E
```

**Design reason:** Deliveries from SO often call `moves._action_assign()` directly (not `picking.action_assign()`). Outgoing serial moves must skip standard assign so serials are not pre-filled before the operator opens Barcode.

---

### 5.3 Purchase receipt (manual mode, serial product)

```mermaid
flowchart TD
    A[Confirm Purchase Order] --> B[Receipt picking created]
    B --> C[moves._action_assign]
    C --> D[Skip standard assign for<br/>incoming serial moves]
    D --> E[Create empty scan slots]
    E --> F{custom_purchase_order<br/>tries extra line?}
    F -->|Manual receipt| G[Blocked by stock_move_line.create]
    F -->|Auto receipt| H[Extra line may be created]
    G --> E
    E --> I[Barcode: scan NEW serial labels]
    I --> J[Lot created on scan]
    J --> K[Validate receipt]
```

**Receipt-specific rules:**

- Operators scan **new** serial numbers (labels on received goods).
- Duplicate serials already in the system are **rejected**.
- On scan, a `stock.production.lot` record is created so the form shows `lot_id` (not only `lot_name`).

---

### 5.4 Mixed transfer — serial + non-tracked products (manual mode)

Non-tracked products are **not shown** in the Barcode grid (only tracked products appear). That causes a validate problem: serials are scanned, but non-tracked lines have `qty_done = 0`.

```mermaid
flowchart TD
    A[Internal transfer:<br/>Serial product + Non-tracked product] --> B[Scan all serials in Barcode]
    B --> C[Press Validate]
    C --> D{Any non-tracked move<br/>with quantity_done = 0?}
    D -->|No| E[Normal validate / backorder if partial]
    D -->|Yes| F[Wizard: Apply full quantity<br/>for non-tracked products?]
    F -->|Apply| G[Set qty_done = demand<br/>only for fully untouched moves]
    G --> H[Re-run validate]
    H --> E
    F -->|Cancel| I[Stop]

    J[Non-tracked partially done<br/>0 < qty < demand] --> K[No wizard for that product]
    K --> L[Standard backorder popup]
```

**Rules for the wizard (`stock.manual.untracked.transfer`):**

| Non-tracked move state | Wizard action |
|------------------------|---------------|
| `quantity_done == 0` | Offer to set full `qty_done` |
| `0 < quantity_done < demand` | **No** auto-fill → standard **Create Backorder?** |
| `quantity_done >= demand` | Skip (already complete) |

**Design reason:** Operators should only confirm auto-fill for products they did not scan. Partial non-tracked quantities still use Odoo’s normal backorder flow.

---

### 5.5 Validate decision tree (manual mode)

```mermaid
flowchart TD
    V[button_validate] --> A{All lines qty_done = 0?}
    A -->|Yes| B[Standard Immediate Transfer wizard]
    A -->|No| C{Manual picking + untracked<br/>moves fully at zero?}
    C -->|Yes| D[Custom non-tracked wizard]
    C -->|No| E[Overprocessed check]
    E --> F{Partial quantities?}
    F -->|Yes| G[Backorder wizard]
    F -->|No| H[action_done — Done]
    D -->|Apply| V
```

---

### 5.6 Package barcode scanning (manual mode, Internal + Delivery)

> Full constraint tables, trash behaviour, validate checks, and Package Builder integration are documented in [`PACKAGE_BARCODE_KNOWLEDGE.md`](../PACKAGE_BARCODE_KNOWLEDGE.md).

Manual serial mode also accepts a **physical package** (`stock.quant.package`) scan.
Scanning the package barcode fills the empty serial slots with every serial
inside the package — the operator can still scan single serials as well. Both
workflows coexist on the same operation type.

> **Important:** Do **not** enable *Move Entire Packages* (`show_entire_packs`)
> on a manual operation type. That native flow writes parallel lines on
> `move_line_ids` and conflicts with the manual scan grid (duplicates, invisible
> lines, no demand limit). Manual mode handles the package scan itself, so leave
> `show_entire_packs = False`.

```mermaid
flowchart TD
    A[Scan package barcode] --> B[Find stock.quant.package<br/>child_of source location]
    B -->|not found| Z[Fallback: generic 'scan product or package' warning]
    B -->|found| C[Read contained quants + serials]
    C --> D{Validate whole package}
    D -->|any serial without lot| R1[Reject: serial/lot packages only]
    D -->|product not on transfer| R2[Reject: wrong product]
    D -->|serial already on transfer| R3[Reject: already scanned]
    D -->|filled + box size > demand| R4[Reject: partial package not allowed]
    D -->|package already scanned| R5[Reject: already scanned]
    D -->|OK| E[Fill each empty slot via _incrementLines<br/>reuses slots, no duplicates]
    E --> F[Set package_id + result_package_id on each line]
    F --> G[Auto-save + reload grid]
```

**Behaviour rules (as implemented):**

| Situation | Result |
|-----------|--------|
| Package demand fits exactly / within remaining | Fills all serials into slots |
| Package holds **more** than remaining demand | **Whole scan rejected** (no partial fill) |
| A serial in the package is already scanned/reserved | Whole scan rejected |
| A product in the package is not on the transfer | Whole scan rejected |
| Package contains a non-serial/lot item | Whole scan rejected |
| Same package scanned twice | "already scanned" |
| Scan a single serial after a package | Works (normal serial path) |

**Package reference:** filled lines keep `result_package_id` (and `package_id`)
set to the scanned package, so on delivery the box ships **intact** as the same
package. Serials scanned **individually** stay loose (no result package).

**Scope:** only **Internal** and **Delivery** (`MANUAL_SERIAL_SOURCE_PRESET_CODES`).
Receipts keep serial-label scanning only; a package scan there falls back to the
native flow.

**Key JS methods (`static/src/js/picking_client_action.js`):**

- `_step_package` — override; looks up the package at the source location and
  dispatches to the manual filler (non-manual / receipt → `_super`).
- `_manualPackageScanValidate` — up-front all-or-nothing validation.
- `_manualPackageScan` — fills slots via the existing `_incrementLines` path and
  stamps the package reference on each line.
- `_manualSerialAlreadyOnTransfer` — duplicate detection by `lot_id` or `lot_name`.

---

## 6. Purchase order — extra line fix

### Symptom

After confirming a PO, **Detailed Operations** showed an **extra line** for untracked (or serial) products:

- One line: `product_uom_qty = 2`, `qty_done = 0` (from standard assign)
- Extra line: `qty_done = 2` (from custom code)

Barcode validate “fixed” it because invalid duplicates were dropped on done.

### Cause

Module **`custom_purchase_order`** runs **after** `super().button_confirm()` and creates a move line per move:

```python
# custom_purchase_order/models/inherited_purchase_order_inherit_custom_po.py
for rec in self.picking_ids.move_ids_without_package:
    self.env['stock.move.line'].create({
        'qty_done': rec.purchase_line_id.product_qty,
        ...
    })
```

That duplicates or conflicts with lines already created by `_action_assign`.

### Fix (Option 2 — in this module)

In `stock.move.line.create`, block that bulk create when **all** of the following are true:

- Incoming receipt
- Operation type is **Manual** serial mode
- `qty_done > 0` and no `lot_id` / `lot_name`

```python
return picking.picking_type_id._is_manual_serial_scan_operation_type()
```

**Design reason:** Fix lives in `stock_barcode_manual_serial` with a one-line condition instead of many cleanup hooks. **Automatic** receipt mode is unchanged (custom PO line still created).

**Alternative (not implemented):** Add `if serial_assignment_mode == 'manual': continue` in `custom_purchase_order` — cleaner at source, but touches another module.

---

## 7. Module file map

| Path | Purpose |
|------|---------|
| `models/stock_picking_type.py` | `serial_assignment_mode` field; auto lot settings per mode |
| `models/stock_picking.py` | Placeholder reconcile, barcode state, validate wizard hook, assign prep |
| `models/stock_move.py` | Skip standard assign for all manual serial moves; hook assign prep |
| `models/stock_move_line.py` | Scan validation, receipt lot-on-scan, block custom PO bulk creates |
| `wizard/stock_manual_untracked_transfer.py` | Mixed picking validate wizard |
| `static/src/js/picking_client_action.js` | Barcode scan flow, save-on-scan, trash, receipt/internal overrides |
| `static/src/js/lines_widget.js` | Clear-scan button UI |
| `controllers/main.py` | RPC to clear a scan line from Barcode |

---

## 8. Related changes in other modules

### 8.1 `lot_serial_traceability`

| File | Change | Reason |
|------|--------|--------|
| `models/stock_picking.py` | Skip post-assign lot **replacement** when `serial_assignment_mode == 'manual'` | After assign, traceability was swapping `lot_id` on empty placeholder lines, pre-filling serials before Barcode |
| `models/stock_move.py` | `_use_custom_serial_reservation` hook | Manual module returns `False` to disable auto-reserve in manual mode |
| `models/stock_move_line.py` | `_include_on_hand_reserved_lots_for_selection` hook | Manual module enables on-hand lot selection for internal/delivery scan |

Barcode-specific code was **moved out** of `lot_serial_traceability` into this module to keep responsibilities separate.

### 8.2 `custom_purchase_order` (not modified — interaction only)

| Behaviour | Impact |
|-----------|--------|
| Creates `qty_done = full PO qty` line on every move after PO confirm | Extra Detailed Operations line on manual receipts |
| **Mitigation** | Blocked in `stock_barcode_manual_serial` `stock.move.line.create` for manual incoming pickings |

---

## 9. Design decisions summary

| Decision | Why |
|----------|-----|
| Setting on **operation type**, not product | Same product may be received manually but delivered automatically; warehouse process drives behaviour |
| **Automatic** mode untouched | Avoid regressions for sites not using Barcode scan grids |
| Use `move_line_nosuggest_ids` in Barcode | Odoo uses this field for unreserved operation lines; matches “empty slot” UX |
| **Reconcile** placeholder count to demand | Prevents too many/few rows after assign, re-assign, or bad integrations |
| Skip `_action_assign` for all manual serial moves (internal, delivery, receipt) | Avoids auto-reserving serials before barcode scan; PO/SO paths call `moves._action_assign()` directly |
| `_prepare_manual_barcode_scan` clears scans on re-assign | Re-check availability rebuilds empty slots; pick-from-stock moves unreserve before reconcile |
| Receipt: create **lot on scan** | Form view shows `lot_id` column; matches operator expectation vs hidden `lot_name` only |
| Receipt: **reject duplicate** serials | Receipt scans new labels; existing serial in DB means wrong label or data entry error |
| Mixed picking: **wizard** for non-tracked (not silent auto-fill) | Operator explicitly confirms full qty for products not shown in Barcode |
| Block custom PO line in **create** (Option 2) | Minimal code; stops duplicate at source for all product types on manual receipts |

---

## 10. Operator cheat sheet

### Internal / Delivery (manual)

1. Check Availability → see empty serial slots (= demand).
2. Open Barcode → scan serials from source location.
3. Wrong scan → use trash / clear on the line.
4. Validate when all slots filled.
5. Re-assign before validate → scans cleared, start again.

### Receipt (manual)

1. Confirm PO → receipt with empty serial slots (no extra line if Option 2 active).
2. Barcode → scan each **new** serial label.
3. Validate.

### Mixed serial + non-tracked (manual internal)

1. Scan serials in Barcode.
2. Validate → wizard asks to apply full qty for non-tracked products → **Apply**.
3. If non-tracked was partially entered on the form → expect **backorder** instead.

---

## 11. Troubleshooting

| Issue | Likely cause | What to check |
|-------|--------------|---------------|
| Serials pre-filled on open Barcode | Auto mode or traceability lot swap | Operation type = Manual; upgrade module; Check Availability again |
| Extra line on PO receipt | `custom_purchase_order` bulk create | Manual receipt + module 13.0.1.0.19+; confirm new PO |
| “Serial already exists” on receipt | Scanned label matches existing lot | Scan a new label |
| Partial validate on mixed transfer | Non-tracked not filled | Use Apply on non-tracked wizard, or enter qty on form |
| “Assign Serial Numbers” blocked | Manual mode | Use Barcode to scan instead |
| Barcode shows wrong line count | Stale placeholders | Check Availability or reopen Barcode (reconcile runs) |

---

## 12. Upgrade & testing checklist

```bash
-u stock_barcode_manual_serial
```

Then hard-refresh browser (Ctrl+Shift+R).

| Test | Expected |
|------|----------|
| Manual internal, serial only | N empty slots → scan N → validate |
| Manual delivery from SO | No pre-assigned serials; scan from source |
| Manual PO receipt, serial | N slots; no extra `qty_done` line |
| Manual PO receipt, untracked qty 2 | One line `product_uom_qty=2`, `qty_done=0` |
| Mixed internal serial + untracked | Wizard on validate → Apply → done |
| Partial non-tracked on form | Backorder wizard, no silent fill |
| Operation type = Automatic | Standard Odoo behaviour |

---

## 13. Version history (high level)

| Version | Notes |
|---------|--------|
| 13.0.1.0.10+ | Operation-type lot settings migration |
| 13.0.1.0.14+ | Receipt lot-on-scan; delivery manual assign skip |
| 13.0.1.0.17+ | Block custom PO bulk line (serial → all manual incoming) |
| 13.0.1.0.18+ | Mixed picking non-tracked validate wizard |
| 13.0.1.0.19 | Option 2: block custom PO create for all products on manual incoming |

---

## 14. Glossary

| Term | Meaning |
|------|---------|
| **Manual serial scan** | Operation type setting: scan serials in Barcode instead of auto-reserve |
| **Scan slot / placeholder** | Empty move line waiting for one serial scan |
| **Reconcile** | Python logic that deletes extra empty lines and creates missing ones to match demand |
| **Nosuggest lines** | `move_line_nosuggest_ids` — operation lines with zero reserved qty |
| **Bulk qty_done line** | Extra line from `custom_purchase_order` with full `qty_done` and no reservation |

---

*For code-level details, start with `stock_picking_type.py` (settings) and `stock_picking._prepare_manual_barcode_scan` (placeholder engine).*
