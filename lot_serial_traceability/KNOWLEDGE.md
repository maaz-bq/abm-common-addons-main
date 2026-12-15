# Single-Line Manufacturing — Barcode, Assembly, QC & Material Conversion Knowledge Base

**Primary module:** `lot_serial_traceability` (version `13.0.1.0.3`, Odoo 13.0)
**Scope of this document:** the *end-to-end* single-line manufacturing flow —
serial/lot generation → label printing → barcode scan → assembly → QC → material
conversion → warehouse movement → traceability.

This is the **master process document**. It is placed in `lot_serial_traceability`
because that module is the hub of the process (it holds the assembly, QC, and
material-conversion logic and sits between `custom_manufacture_order` below it and
`barcode_input` / `stock_barcode_manual_serial` above it).

> **Companion docs (do not duplicate here):**
> - **Module dependency tree & install checklist** → [`MODULE_DEPENDENCIES.md`](MODULE_DEPENDENCIES.md)
>   (what to install on a new DB and which module adds which feature).
> - Warehouse barcode scanning (receipts / internal / delivery, manual serial mode)
>   is documented in `stock_barcode_manual_serial/KNOWLEDGE.md`.
> - This file links to those documents where the process reaches the warehouse.

---

## 1. Modules involved & why the knowledge is split this way

| Module | Role in the process | Has its own doc? |
|--------|---------------------|------------------|
| `custom_manufacture_order` | Defines **Material Conversion** (`single.line.mo2.head`) and the **Conversion Standard** (`single.line.mo2.std.head`) recipe model; classic MRP customisations | Covered here |
| `lot_serial_traceability` | **Core of this process**: serial/lot rules, pre-generation, labels, assembly, QC, material-conversion override, traceability | **This file** |
| `barcode_input` | Shop-floor barcode UI: scan Conversion Standard → scan raw serials → assemble → QC | Covered here |
| `stock_barcode` | Odoo warehouse Barcode client action (base) | Standard Odoo behaviour |
| `stock_barcode_manual_serial` | Manual serial scanning in the warehouse Barcode app | **`stock_barcode_manual_serial/KNOWLEDGE.md`** |

### Dependency graph

```mermaid
flowchart TD
    CMO[custom_manufacture_order] --> LST[lot_serial_traceability]
    LST --> BI[barcode_input]
    LST --> SBM[stock_barcode_manual_serial]
    SB[stock_barcode] --> SBM
```

| Module | Depends on |
|--------|------------|
| `custom_manufacture_order` | `requisition_management`, `mrp`, `custom_stock`, `custom_account_day_book`, `custom_hr_employee` |
| `lot_serial_traceability` | `mrp`, `stock`, `custom_manufacture_order` |
| `barcode_input` | `barcodes`, `web`, `lot_serial_traceability`, `stock`, `mrp` |
| `stock_barcode` | `barcodes`, `stock`, `web_tour` |
| `stock_barcode_manual_serial` | `stock_barcode`, `stock`, `lot_serial_traceability` |

### Recommended documentation split

- **This file** → the manufacturing process (generation, print, assembly, QC,
  material conversion, traceability). Keep here because these models live here.
- **`stock_barcode_manual_serial/KNOWLEDGE.md`** → warehouse barcode scanning
  mechanics. Already exists; keep it separate.
- Optionally add a short pointer file in `barcode_input` and
  `custom_manufacture_order` that just links back to this file (§13 gives the text).

---

## 2. Glossary (read this first)

| Term | Model / field | Meaning |
|------|---------------|---------|
| **Conversion Standard (MCS)** | `single.line.mo2.std.head` | The "recipe": which raw materials (RM) and how many make one finished good (FG). Barcode-scanned by its `code` (e.g. `MCS000123`). |
| **Body part** | `single.line.mo2.std.head.body_part_rm_line_id` | Which RM line is the identifying "body" serial of the unit. |
| **Tracked-in-assembly RM** | `single.line.mo2.std.rm.line.track_in_assembly` | RM lines whose serials must be scanned during assembly (auto-set when the product is lot/serial tracked). |
| **Assembly** | `single.line.mo2.assembly` | One physical unit being built: links the body serial + raw serials, then (after QC) the finished serial. Barcode `code` = `MCS…/ASM…`. |
| **Serial/Lot rule** | `serial.lot.rule` | Prefix + `ir.sequence` + suffix formula to generate serial/lot names. |
| **Pre-generated label** | `stock.production.lot` with `linked_with_stock = False` | A serial/lot printed as a sticker **before** it exists in stock. |
| **Used in assembly** | `stock.production.lot.used_in_assembly` | True once a serial is linked to any assembly (body, raw, or FG). Prevents reuse. |
| **Material Conversion (MC)** | `single.line.mo2.head` | The document that consumes RM and produces FG into stock (`code` = `MC/0000001`). |
| **Assembled conversion** | `single.line.mo2.std.head.is_assembled_conversion` | When set, the MC must consume QC-checked assemblies (serial-aware). |

---

## 3. End-to-end flow (bird's-eye view)

```mermaid
flowchart TD
    subgraph Setup [Phase 0 - Master data]
        A0[Create Conversion Standard<br/>single.line.mo2.std.head + code MCS]
        A1[Create Serial/Lot Rules<br/>serial.lot.rule]
        A2[Set product tracking + lot sequence]
    end

    subgraph Gen [Phase 1 - Generate & print labels]
        B0[Pre-generate serials<br/>serial.lot.pregenerate.wizard]
        B1[stock.production.lot<br/>linked_with_stock = False]
        B2[Print ZPL / PDF stickers<br/>lot.sticker.print.wizard]
    end

    subgraph Asm [Phase 2 - Assembly]
        C0[Scan MCS code -> barcode_input]
        C1[Scan raw material serials]
        C2[single.line.mo2.assembly<br/>state = assembled]
    end

    subgraph QC [Phase 3 - Quality control]
        D0[Scan assembly code]
        D1[Scan finished-good serial]
        D2[finished_lot_id set<br/>state = qc_checked]
    end

    subgraph MC [Phase 4 - Material conversion]
        E0[Select QC-checked assemblies<br/>action_material_conversion]
        E1[single.line.mo2.head draft -> confirm]
        E2[action_done: consume RM serials,<br/>produce FG serials into stock<br/>state = produced]
    end

    subgraph WH [Phase 5 - Warehouse]
        F0[Receipts / Internal / Delivery<br/>stock_barcode_manual_serial]
    end

    subgraph TR [Phase 6 - Traceability]
        G0[traceability.by.serial.wizard]
        G1[assembly.traceability<br/>classic MRP path]
    end

    Setup --> Gen --> Asm --> QC --> MC --> WH
    MC --> TR
    Asm --> TR
```

---

## 4. Phase 0 — Master data setup

### 4.1 Conversion Standard (the recipe)
Model `single.line.mo2.std.head` (base in `custom_manufacture_order`, extended in
`lot_serial_traceability/models/single_line_mo2_std_head.py`).

- `product_id` — the finished good produced.
- `rm_line_ids` (`single.line.mo2.std.rm.line`) — raw materials + quantity per unit.
- `code` — **MCS barcode**, auto-generated on create from a per-company sequence
  (`MCS` + 6 digits). Company `short_code` (`GDL`/`AEL`/`WBL`) selects the sequence;
  defaults to GDL.
- `body_part_rm_line_id` — which RM line is the body serial.
- `is_assembled_conversion` — set when this recipe must be produced via QC-checked
  assemblies (serial-aware material conversion).
- Must be in **state `done`** before it can be scanned/used in an assembly
  (assembly `std_head_id` domain is `[('state','=','done')]`).

**`track_in_assembly` auto-sync:** `single.line.mo2.std.rm.line.track_in_assembly`
is computed True when the RM product is lot/serial tracked. When a product's
tracking changes, `product.product.write()` calls
`single.line.mo2.std.head._sync_track_in_assembly_for_products()` to refresh the
flag on every affected standard. Only `track_in_assembly` RM lines require serial
scans during assembly.

### 4.2 Serial/Lot generation rules
Model `serial.lot.rule` (`models/serial_lot_rule.py`):
- `prefix` + `sequence_id.next_by_id()` + `suffix` → produced by `_next_value()`.
- `product_ids` — products the rule applies to (or assign per product via
  `product.template.serial_lot_rule_id`).

### 4.3 Product configuration
- `product.template.is_assembly` — marks a product as an assembly item (a scanned
  assembly product is handled specially by `barcode_input`, not as a raw material).
- `product.template.serial_lot_rule_id` — default rule for that product.
- Standard `product.lot_sequence_id` — fallback sequence used when producing FG
  serials during material conversion.

---

## 5. Phase 1 — Barcode / serial generation & label printing

### 5.1 Pre-generate serials/lots (before they enter stock)
Wizard `serial.lot.pregenerate.wizard` (`wizards/serial_lot_pregenerate_wizard.py`),
menu **Generate Serials**:

1. Pick `product_id` (must be lot/serial tracked) and `quantity`.
2. Optionally pick a `rule_id` (defaults from `product.serial_lot_rule_id`).
3. `action_generate()` loops `quantity` times:
   - Name from `rule.next_by_id()`, else `ir.sequence` `stock.lot.serial`.
   - Creates `stock.production.lot` with **`linked_with_stock = False`**
     (label exists, but is not yet in stock).

**Uniqueness:** `stock.production.lot` has an SQL constraint `unique(name)` —
serial numbers are globally unique across all products (see
`models/stock_production_lot.py`).

**Lot state (`lot_state`, computed):**
- `available_for_use` — no on-hand quantity yet (freshly pre-generated).
- `in_stock` — has quantity in an internal/transit location.

### 5.2 Print stickers
Wizard `lot.sticker.print.wizard` (`wizards/lot_sticker_print_wizard.py`) +
`dynamic.sticker.format` (`models/dynamic_sticker_format.py`):
- ZPL reports: `report/lot_serial_zpl_*` (1x2, 1.5x1, 4x3 label sizes).
- PDF reports: `report/lot_serial_pdf_*` with matching paperformats.
- `dynamic.sticker.format` chooses default layout; `stock.production.lot.abm_truncate_zpl_label_text()`
  shortens human-readable text on small labels (the lot name itself is never truncated).

---

## 6. Phase 2 — Assembly (scan raw serials onto one unit)

Result model: `single.line.mo2.assembly` (`models/slmo_assembly.py`).
State machine: `draft → assembled → qc_checked → produced`.

### 6.1 Assembly code generation
On create, if no `code` is given and `std_head_id` is set, the code becomes
`<MCS code>/<ASM sequence>` (e.g. `MCS000123/ASM00000045`). The ASM part uses a
per-company sequence (`ASM` + 8 digits), selected by company `short_code`
(default GDL).

### 6.2 Two entry points

**A. Barcode shop-floor UI (`barcode_input`)** — the primary flow:

```mermaid
flowchart TD
    S0[Scan page] -->|scan MCS code| S1["/barcode_input/scan<br/>find single.line.mo2.std.head"]
    S1 --> S2[Result page]
    S2 -->|scan RM barcode/serial| S3["/barcode_input/scan_raw_material"]
    S3 -->|valid tracked RM| S4[Add line to grid]
    S3 -->|is_assembly product| S5[Capture assembly code]
    S3 -->|used_in_assembly| REJ[Reject: already used]
    S4 --> S6{"check_completion:<br/>scanned == track_in_assembly qty?"}
    S6 -->|no| S2
    S6 -->|yes| S7["create_next / end_session<br/>create assembly (assembled)"]
```

Controller `barcode_input/controllers/main.py` routes:
| Route | Purpose |
|-------|---------|
| `/barcode_input/scan` | Look up `single.line.mo2.std.head` by `code`; open result page. |
| `/barcode_input/scan_raw_material` | Resolve barcode → product or lot; reject lots already `used_in_assembly`; reject pre-generated lots not `linked_with_stock`; validate the product is a `track_in_assembly` RM of the standard. |
| `/barcode_input/check_completion` | True when scanned counts match every `track_in_assembly` RM quantity. |
| `/barcode_input/create_next` | Validate, then create an `assembled` assembly and stay on the page. Optional `assembly_code` (from scanning an assembly-product barcode). |
| `/barcode_input/end_session` | Same, then return to the scan page. |

Validation rules enforced during scan:
- A serial already `used_in_assembly` → *"This barcode is already used in a assembly"*.
- A pre-generated serial not yet `linked_with_stock` → *"This serial is not linked with stock"*.
- A product not in the standard's `track_in_assembly` RM lines → rejected.

**B. Odoo backend wizards** (touch-screen friendly, no barcode gun):
- `slmo.assembly.create.wizard` — pick the Conversion Standard, then launch the
  touch wizard or create directly.
- `slmo.assembly.touch.wizard` (+ `.line`) — type/scan serials one at a time
  (`action_add_serial`, Enter key handled by
  `static/src/js/assembly_serial_input.js`), then `action_done` /
  `action_end_session`. `static/src/js/form_controller_touch_wizard.js` keeps the
  form in edit mode and hides Save/Edit for a kiosk feel.

### 6.3 Server-side validation (`action_done_assembly`)
For every RM in the standard whose product is lot/serial tracked, the number of
scanned serials must exactly equal the standard quantity, else a `ValidationError`.
On success `state = 'assembled'`.

### 6.4 `used_in_assembly` bookkeeping
`single.line.mo2.assembly` and its raw lines maintain
`stock.production.lot.used_in_assembly` on create/write/unlink:
- `_set_used_in_assembly(lot_ids, value)` — batch toggle.
- `_lots_still_used_in_assembly(lot_ids)` — before clearing, verify no other
  assembly still references the lot.

This is what makes a scanned serial single-use across the whole assembly stage
(body, raw, or finished good).

---

## 7. Phase 3 — Quality Control (assign the finished-good serial)

QC is where the built unit gets its **finished-good serial** and is accepted.

### 7.1 Barcode QC page (`barcode_input`)
Client action `barcode_input.qc_check_page`, menu **QC Check**:

```mermaid
flowchart TD
    Q0[QC page] -->|scan assembly code| Q1["/qc_check_scan_assembly<br/>find assembly in 'assembled' state"]
    Q1 -->|ok| Q2[Step: scan FG serial]
    Q2 -->|scan FG serial| Q3["/qc_check_scan_fg"]
    Q3 -->|lot valid & not used| Q4[finished_lot_id set<br/>state = qc_checked]
    Q3 -->|lot used_in_assembly| REJ[Reject]
```

- `/barcode_input/qc_check_scan_assembly` — assembly must be in `assembled` state.
- `/barcode_input/qc_check_scan_fg` — resolve the scanned serial to a
  `stock.production.lot` of the assembly's product (same company); reject if the
  serial is already `used_in_assembly`; then set `finished_lot_id` and
  `state = 'qc_checked'`.

### 7.2 Backend QC wizard
`single.line.mo2.assembly.action_qc_checked()` opens `slmo.assembly.qc.wizard`
(only allowed from `assembled` state) to enter the FG serial and move to
`qc_checked`.

> Note: `custom_manufacture_order` also has `mo.qc.problem.type` /
> `mo.qc.problem.list` and a `mrp.workcenter.is_qc` flag — that is **work-center
> problem configuration for classic MRP**, distinct from this assembly QC.

---

## 8. Phase 4 — Material Conversion (consume RM, produce FG into stock)

Model `single.line.mo2.head` (base in `custom_manufacture_order`; assembly-aware
override in `lot_serial_traceability/models/single_line_mo2_head_assembly.py`).
State machine: `draft → confirm → done` (document code `MC/` + 7 digits).

### 8.1 Creating the MC from assemblies
`single.line.mo2.assembly.action_material_conversion()` (server action on the
assembly list):
1. Keeps only `qc_checked` assemblies; raises if any non-QC assembly was selected.
2. Finds the current company warehouse's stock location.
3. Creates a **draft** `single.line.mo2.head` with `assembly_ids` = the selected
   assemblies and one `fg_line_ids` (`single.line.mo.fg.line`) per product,
   `qty` = number of assemblies for that product.

### 8.2 Confirm / check
- `action_confirm()` (base) — RM calculation, stock availability, assigns the
  `MC/…` sequence.
- `action_check_assembly()` (override) — refreshes costs, checks availability, and
  enforces that the **number of selected assemblies equals the FG quantity** for
  each assembly product (must be whole numbers).

### 8.3 Done — the serial-aware production (`action_done` override)
This is the heart of material conversion. For each MC:

**Raw-material consumption (RM → virtual Production location):**
- For each RM line, create a `stock.move` from the MC location to the production
  location.
- If the MC has linked assemblies and the RM is tracked, `quantity_done = 0` and
  the actual consumed serials come from each assembly's `raw_serial_line_ids`
  (one `stock.move.line` per raw serial). Otherwise the move is done by quantity.
- Posts/adjusts the stock journal (`account.move`) with `sl_mo_id` linking back to
  the MC, applying output account and other-cost.

**Finished-good production (Production location → MC location):**
- For each FG line, create a `stock.move`.
- If the FG product is tracked and there are linked assemblies: one
  `stock.move.line` per assembly using the assembly's **`finished_lot_id`** (the
  QC serial). Each consumed assembly is then set to **`state = 'produced'`**.
  (If somehow an assembly had no `finished_lot_id`, a fallback `…-FG-<id>` lot is
  created.) Any remaining quantity beyond linked assemblies generates extra
  serials/lots.
- For **non-assembled** conversions with a tracked FG, serials are generated from
  the product's `lot_sequence_id` (`_ensure_fg_tracked_move_lines`).
- Untracked FG is produced by plain quantity.

**Scrap / damage:** RM `damage_qty` creates `stock.scrap` records to the scrap
location with matched journals (damage account from the Conversion Standard).

At the end: `state = 'done'`. The MC form then shows the created serial move lines
split into `rm_serial_move_line_ids` and `fg_serial_move_line_ids`
(`_compute_slmo_serial_move_lines`, based on production-location direction).

```mermaid
flowchart TD
    A[QC-checked assemblies] -->|action_material_conversion| B[single.line.mo2.head draft]
    B -->|action_confirm| C[confirm + MC/ sequence]
    C -->|action_done| D{Assembled conversion?}
    D -->|Yes| E[RM serials from assembly.raw_serial_line_ids<br/>FG serials from assembly.finished_lot_id]
    D -->|No, tracked FG| F[Generate FG serials from lot_sequence_id]
    D -->|No, untracked| G[Produce by quantity]
    E --> H[assembly.state = produced]
    E --> I[state = done]
    F --> I
    G --> I
```

---

## 9. Phase 5 — Warehouse movement (receipts / transfers / deliveries)

Once produced, finished goods move through the warehouse using the Odoo Barcode
app. The **manual serial scanning** behaviour (empty scan slots, scan-one-by-one,
receipt lot-on-scan, mixed picking wizard) is fully documented in:

➡️ **`stock_barcode_manual_serial/KNOWLEDGE.md`**

Key integration points back into this module:
| Where | What |
|-------|------|
| `lot_serial_traceability/models/stock_move.py` | `_use_custom_serial_reservation()` hook + custom serial reservation / generation used by warehouse moves. |
| `lot_serial_traceability/models/stock_move_line.py` | `available_lot_ids` + `_include_on_hand_reserved_lots_for_selection()` hook. |
| `lot_serial_traceability/models/stock_picking.py` | `action_assign()` post-assign lot replacement, **skipped** when the operation type is in manual serial mode. |

### 9.1 Browser console testing (simulate barcode scans)

Use this when testing warehouse transfers in the Barcode app without printing or
physically scanning labels. The physical scanner and the console both fire the same
event the client action listens for (`core.bus` → `barcode_scanned`).

**Prerequisites:**
1. Enable **developer mode** (`?debug=assets` in the URL, or Settings → Activate
   the developer tools) so `odoo.__DEBUG__` is available.
2. Open the transfer in the **Barcode** client action (internal transfer,
   delivery, etc.).
3. Run commands in the browser **DevTools console** while that screen is active.

**Helper snippet** (paste once, then call repeatedly):

```js
const scan = (code) =>
  odoo.__DEBUG__.services['web.core'].bus.trigger('barcode_scanned', String(code));

async function scanOne(code, delayMs = 500) {
  scan(code);
  await new Promise(r => setTimeout(r, delayMs));
}

// one at a time
await scanOne('DEMO-BC-SN-LOOSE-001');
await scanOne('DEMO-BC-SN-LOOSE-002');
```

**Scan several serials in sequence** (wait between each so auto-save can finish):

```js
async function scanAll(codes, delayMs = 500) {
  for (const c of codes) {
    await scanOne(c, delayMs);
  }
}

scanAll([
  'DEMO-BC-SN-LOOSE-001',
  'DEMO-BC-SN-LOOSE-002',
  'DEMO-BC-SN-LOOSE-003',
  'DEMO-BC-SN-LOOSE-004',
  'DEMO-BC-SN-LOOSE-005',
]);
```

**Other useful codes:**
| Scan value | Effect |
|------------|--------|
| `DEMO-BC-PACK-5A` | Whole package (delivery C3) |
| `DEMO-BC-PKG-24` | Bulk product packaging (C5) |
| `O-BTN-validate` | Validate button |
| `O-BTN-pack` | Put in Pack button |

Replace demo values with real serial names, package names, or product barcodes from
your database.

**Tips / cautions:**
- Use **`scanOne` / `scanAll` with a delay** (~500 ms). Manual serial mode
  auto-saves after each scan; firing scans too fast can produce a transient warning
  such as *"Record does not exist or has been deleted (stock.move.line…)"* when the
  UI tries to write a placeholder line the server already reconciled away.
- If a serial appears filled but you see that warning, **refresh the barcode page**
  and confirm the serial persisted before validating.
- Demo data for these examples: `/odoo/custom/13.0/db_scripts/run_barcode_demo.sh`
  (see `barcode_demo_summary.txt` for document numbers and scan values).

For manual serial slot behaviour, receipt lot-on-scan, and mixed picking, see
➡️ **`stock_barcode_manual_serial/KNOWLEDGE.md`**.

---

## 10. Phase 6 — Traceability

### 10.1 Single-line MO (assembly) path
- `single.line.mo2.assembly` itself is the trace record: it links body serial
  (`body_lot_id`), raw serials (`raw_serial_line_ids.lot_id`, mirrored into
  `raw_serial_lot_ids` for search), and the finished serial (`finished_lot_id`).
- The Material Conversion form shows the RM/FG serial move lines it created.

### 10.2 Classic MRP path
- `assembly.traceability` (+ `.line`) is auto-created on
  `mrp.production.button_mark_done()` via `_create_assembly_traceability()`,
  linking body/raw/finished lots for standard manufacturing orders.

### 10.3 Search by serial
- Wizard `traceability.by.serial.wizard` (menu under Traceability): enter a serial
  → open its traceability / lot form.

---

## 11. State machines (quick reference)

**Assembly (`single.line.mo2.assembly.state`):**
```
draft ──(scan RM serials / action_done_assembly)──▶ assembled
assembled ──(scan FG serial / QC wizard)──▶ qc_checked
qc_checked ──(Material Conversion done)──▶ produced
```

**Material Conversion (`single.line.mo2.head.state`):**
```
draft ──(action_confirm)──▶ confirm ──(action_done)──▶ done
```

**Lot/serial lifecycle:**
```
pregenerate (linked_with_stock=False, lot_state=available_for_use)
   └─ scanned into assembly → used_in_assembly=True
        └─ produced into stock → lot_state=in_stock
```

---

## 12. Field & sequence reference (documentation anchors)

| Concept | Model.field / sequence code |
|---------|-----------------------------|
| Conversion Standard barcode | `single.line.mo2.std.head.code` (seq `slmo.material.conversion.standard.<gdl/ael/wbl>`, prefix `MCS`, pad 6) |
| Assembly barcode | `single.line.mo2.assembly.code` (seq `slmo.assembly.code.<gdl/ael/wbl>`, prefix `ASM`, pad 8) |
| Material Conversion document | `single.line.mo2.head.code` (seq `single_line_mo_code`, prefix `MC/`, pad 7) |
| Body serial | `single.line.mo2.assembly.body_lot_id` |
| Raw serials | `single.line.mo2.assembly.raw_serial_line_ids` → `lot_id` |
| FG serial (post-QC) | `single.line.mo2.assembly.finished_lot_id` |
| RM requires scan in assembly | `single.line.mo2.std.rm.line.track_in_assembly` |
| Assembled (serial-aware) conversion | `single.line.mo2.std.head.is_assembled_conversion` |
| Pre-generated (not yet in stock) | `stock.production.lot.linked_with_stock = False` |
| Serial already consumed | `stock.production.lot.used_in_assembly` |
| Lot has stock | `stock.production.lot.lot_state` (`available_for_use` / `in_stock`) |
| Serial/lot name formula | `serial.lot.rule` (`prefix` + `sequence_id` + `suffix`) |
| Company selector for sequences | `res.company.short_code` (`GDL`/`AEL`/`WBL`; default GDL) |

---

## 13. File map (what lives where)

### `lot_serial_traceability`
| File | Purpose |
|------|---------|
| `models/serial_lot_rule.py` | `serial.lot.rule` — name generation formula |
| `models/stock_production_lot.py` | `linked_with_stock`, `used_in_assembly`, `lot_state`, unique-serial constraint, archive guard, label text truncation |
| `models/product_template.py` / `product_product.py` | `is_assembly`, `serial_lot_rule_id`, tracking→`track_in_assembly` sync |
| `models/mrp_bom.py` / `mrp_bom_line.py` | `body_component_id`, `requires_serial_lot` |
| `models/slmo_assembly.py` | `single.line.mo2.assembly` (+ `.raw`) — assembly, QC action, material-conversion action, `used_in_assembly` bookkeeping |
| `models/single_line_mo2_std_head.py` | Conversion Standard `code`, `is_assembled_conversion`, `body_part_rm_line_id`, `track_in_assembly` sync, `name_search` by code |
| `models/single_line_mo2_std_rm_line.py` | `track_in_assembly` compute |
| `models/single_line_mo2_head_assembly.py` | Material Conversion override: `assembly_ids`, `action_check_assembly`, serial-aware `action_done` |
| `models/assembly_traceability.py` | Classic MRP trace records |
| `models/mrp_production.py` | Assembly serial validation button, trace creation on MO done |
| `models/stock_move.py` / `stock_move_line.py` / `stock_picking.py` | Custom serial reservation hooks (used by warehouse barcode) |
| `models/dynamic_sticker_format.py` | Sticker layout config |
| `wizards/serial_lot_pregenerate_wizard.py` | Bulk pre-generate serials/lots |
| `wizards/slmo_assembly_create_wizard.py` / `slmo_assembly_touch_wizard.py` | Backend assembly entry (touch UI) |
| `wizards/slmo_assembly_qc_wizard.py` | Backend QC serial entry |
| `wizards/lot_sticker_print_wizard.py` | Label printing |
| `wizards/traceability_by_serial_wizard.py` | Search by serial |
| `data/slmo_sequences.xml` | MCS + ASM per-company sequences |
| `report/lot_serial_{zpl,pdf}_*` | Label templates & reports |
| `static/src/js/assembly_serial_input.js`, `form_controller_touch_wizard.js` | Touch-wizard UX |

### `custom_manufacture_order` (base models used here)
| File | Purpose |
|------|---------|
| `models/single_line_mo2.py` | `single.line.mo2.head` (Material Conversion) + `.rm.line` / `.fg.line` |
| `models/single_line_mo2_standard.py` | `single.line.mo2.std.head` (Conversion Standard) + `.rm.line` |
| `views/code_sequence_views.xml` | `MC/` sequence (`single_line_mo_code`) |
| `models/mo_qc_problem_*` , workcenter `is_qc` | Classic MRP QC problem config (separate from assembly QC) |

### `barcode_input`
| File | Purpose |
|------|---------|
| `controllers/main.py` | All scan/QC RPC routes (no models) |
| `static/src/js/barcode_input_scan_page.js` / `_result_page.js` / `_qc_check_page.js` | Shop-floor scan & QC client actions |
| `views/barcode_input_views.xml` | Client actions + Manufacturing menus (Scan, QC Check) |

---

## 14. Gaps / cautions (verified in code)

1. **Missing wizard model:** `mrp.production.action_assembly_serial_validation()`
   (in `lot_serial_traceability/models/mrp_production.py`) references
   `assembly.serial.validation.wizard`, which is **not implemented** in these
   modules — that MO button will fail unless the model is added elsewhere.
2. **Two distinct QC concepts:** assembly QC (`slmo.assembly` / `barcode_input`) vs
   work-center problem config (`custom_manufacture_order`). Don't conflate them.
3. **Two distinct barcode UIs:** `barcode_input` = shop-floor assembly/QC;
   `stock_barcode` (+ `stock_barcode_manual_serial`) = warehouse logistics.
4. **`res.company.short_code`** drives MCS/ASM sequence selection but is **not
   defined in these five modules** (expected on a company customisation elsewhere);
   sequences default to the GDL variant when absent.
5. **Global serial uniqueness:** `stock.production.lot` enforces `unique(name)`
   across all products — a scanned label can never be reused, even on a different
   product.

---

## 15. Operator cheat sheet

**Assembly (shop floor, `barcode_input`):**
1. Open **Manufacturing → Barcode Scan**. Scan the Conversion Standard (MCS) label.
2. Scan each required raw-material serial. The page tells you when the count is met.
3. **Create Next** (build another) or **End Session** (finish) → assembly is
   `assembled`.

**QC:**
1. Open **Manufacturing → QC Check**. Scan the assembly code.
2. Scan the finished-good serial label → assembly becomes `qc_checked`.

**Material Conversion:**
1. Select QC-checked assemblies → **Material Conversion** (creates a draft MC).
2. **Confirm** → **Mark as Done**. RM serials are consumed, FG serials enter stock,
   assemblies become `produced`.

**Warehouse:** see `stock_barcode_manual_serial/KNOWLEDGE.md`.

---

*Start reading code at `models/slmo_assembly.py` (assembly + QC + MC trigger) and
`models/single_line_mo2_head_assembly.py` (`action_done`, the serial-aware
production). For the shop-floor UI, read `barcode_input/controllers/main.py`.*
