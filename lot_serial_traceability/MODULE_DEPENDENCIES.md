# Lot & Serial Traceability — Module Dependency Tree

**Purpose:** Quick reference for developers setting up a **new Odoo 13 database**.
Use this to decide which modules to install for each feature.

**Addon paths (typical):**

```
/odoo/odoo-13.0/addons/
/odoo/odoo-13.0/odoo/addons/
/odoo/custom/13.0/abm-common-addons
/odoo/custom/13.0/abm-eng-custom-addons
```

All modules below live under `abm-common-addons` unless noted.

---

## Install recipes (copy-paste checklist)

| Goal | Install these modules (in dependency order) |
|------|---------------------------------------------|
| **Core serial/lot rules, labels, assembly, traceability** | `custom_manufacture_order` → `lot_serial_traceability` |
| **Shop-floor assembly scanning (Conversion Standard → raw serials → QC)** | Above + `barcode_input` |
| **Warehouse Barcode app (base)** | `stock_barcode` |
| **Manual serial scan on Receipt / Internal / Delivery** | `stock_barcode` → `lot_serial_traceability` → `stock_barcode_manual_serial` |
| **Pre-build packages by scanning serials (no transfer)** | `stock_package_builder` |
| **Scan pre-built packages on internal/delivery transfers** | `stock_package_builder` + `stock_barcode_manual_serial` (operational pair; see §5) |
| **Warranty policies, activation on delivery, claims by serial** | `lot_serial_traceability` → `warranty_management` |
| **Bulk-assign serials to existing untracked on-hand stock** | `stock_sn_retrofit` |
| **Use product lot sequence when retrofitting** | `product_lot_sequence` + `stock_sn_retrofit` |

> **Minimum for the full manufacturing → warehouse flow:**  
> `custom_manufacture_order`, `lot_serial_traceability`, `barcode_input`, `stock_barcode`, `stock_barcode_manual_serial`  
> Add `stock_package_builder` when operators pack serials into boxes before delivery.

---

## Dependency tree

### Direct manifest dependencies (ABM serial-tracking stack)

```mermaid
flowchart TD
    subgraph Odoo["Odoo 13 core (auto-installed with apps)"]
        mrp[mrp]
        stock[stock]
        sale_stock[sale_stock]
        barcodes[barcodes]
        web[web]
        web_tour[web_tour]
    end

    subgraph Prereq["Prerequisite — abm-common-addons"]
        CMO[custom_manufacture_order]
    end

    subgraph PrereqEng["Prerequisite — abm-eng-custom-addons"]
        RM[requisition_management]
    end

    RM --> CMO
    mrp --> CMO
    stock --> CMO
    CMO --> LST

    mrp --> LST
    stock --> LST
    LST[lot_serial_traceability]

    LST --> BI[barcode_input]
    LST --> WM[warranty_management]
    LST --> SBM[stock_barcode_manual_serial]

    barcodes --> BI
    web --> BI
    mrp --> BI
    stock --> BI

    barcodes --> SB[stock_barcode]
    stock --> SB
    web_tour --> SB
    SB --> SBM
    stock --> SBM

    barcodes --> SPB[stock_package_builder]
    stock --> SPB
    mail[mail] --> SPB

    stock --> SNR[stock_sn_retrofit]
    stock --> PLS[product_lot_sequence]
```

### `custom_manufacture_order` — upstream chain (install side-effect)

`lot_serial_traceability` **requires** `custom_manufacture_order`. Installing it pulls in a
wider ABM manufacturing stack. Direct depends:

| Module | Path |
|--------|------|
| `requisition_management` | `abm-eng-custom-addons` |
| `mrp` | Odoo core |
| `custom_stock` | `abm-common-addons` |
| `custom_account_day_book` | `abm-common-addons` |
| `custom_hr_employee` | `abm-common-addons` |

`requisition_management` itself depends on `custom_purchase_order` (eng addons), which
cascades further. Treat `custom_manufacture_order` as the **manufacturing platform**
module — install it once; Odoo resolves the rest.

---

## Module catalog

| Module | Version | What it adds | Manifest depends on |
|--------|---------|--------------|---------------------|
| **`lot_serial_traceability`** | 13.0.1.0.3 | **Foundation module.** Serial/lot generation rules (`serial.lot.rule`), pre-generation wizard, dynamic sticker formats (ZPL/PDF labels), BoM tracked-component flags, single-line assembly (`single.line.mo2.assembly`) with QC, material-conversion override for assembled products, `used_in_assembly` / `linked_with_stock` on lots, traceability wizards and reports. | `mrp`, `stock`, `custom_manufacture_order` |
| **`custom_manufacture_order`** | 1.0.0 | Material Conversion documents (`single.line.mo2.head`), Conversion Standard recipes (`single.line.mo2.std.head`), classic MRP customisations, QC problem types. **Required** because assembly and conversion models live here and are extended by `lot_serial_traceability`. | `requisition_management`†, `mrp`, `custom_stock`, `custom_account_day_book`, `custom_hr_employee` |
| **`barcode_input`** | 13.0.1.0.0 | Full-screen shop-floor UI: scan Conversion Standard (MCS code) → scan raw-material serials → create assembly → QC check page. JSON controllers under `/barcode_input/*`. | `barcodes`, `web`, `lot_serial_traceability`, `stock`, `mrp` |
| **`stock_barcode`** | 1.0 | Custom/forked Odoo **Inventory Barcode** client action — scan pickings, inventory adjustments, scraps from mobile/barcode UI. Base for warehouse scanning. | `barcodes`, `stock`, `web_tour` |
| **`stock_barcode_manual_serial`** | 13.0.1.0.34 | **Manual serial/lot assignment** per operation type (Receipt, Internal, Delivery). Creates empty scan slots instead of auto-reserving serials. Receipt scans new labels; internal/delivery scan existing stock serials. Package-barcode scan on transfers (whole-box pick). Hides “Put In Pack” (packages built separately). | `stock_barcode`, `stock`, `lot_serial_traceability` |
| **`stock_package_builder`** | 13.0.1.0.15 | **Build Package** / **Generate Package**: create `stock.quant.package` records, scan serial-tracked products into a box at a packing location without a transfer. Single-product packages, audit log via chatter, unpack. | `stock`, `barcodes`, `mail` |
| **`warranty_management`** | 13.0.1.0.0 | Warranty policies per product, warranty records per sold serial, auto-activation on customer delivery, claim registration, replacement history, search-by-serial wizard. | `stock`, `sale_stock`, `lot_serial_traceability` |
| **`stock_sn_retrofit`** | 13.0.1.0.0 | One-off migration tool: when a product switches to **By Unique Serial Number**, bulk-create unique lots/serials for existing untracked on-hand quants in a location tree. | `stock` only |
| **`product_lot_sequence`** | 13.0.1.0.2 | OCA module — define an `ir.sequence` on the product for lot/serial naming. **Not** required by `lot_serial_traceability` (which has its own `serial.lot.rule`). Optional helper for `stock_sn_retrofit` “From product lot sequence” method. | `stock` |

† `requisition_management` is in `abm-eng-custom-addons`.

---

## Operational relationships (not in `depends`)

These modules work together but are **not** linked in `__manifest__.py`:

| From | To | Relationship |
|------|----|--------------|
| `stock_barcode_manual_serial` | `stock_package_builder` | Packages are built ahead of time in **Inventory → Operations → Build Package**. On internal/delivery transfers the Barcode app scans the **package barcode** (or individual serials). “Put In Pack” is hidden in manual-serial mode. |
| `stock_sn_retrofit` | `product_lot_sequence` | Retrofit wizard offers “From product lot sequence” only when `product_lot_sequence` is installed (`lot_sequence_id` on product). |
| `barcode_input` | `lot_serial_traceability` | Reads `single.line.mo2.std.head`, validates `used_in_assembly` / `linked_with_stock` on lots, creates assemblies and QC records defined in `lot_serial_traceability`. |
| `warranty_management` | `lot_serial_traceability` | Links warranty records to `stock.production.lot`; delivery hook on `stock.picking` creates/activates warranty per serial. |

---

## Feature → module map

| Feature | Module(s) |
|---------|-----------|
| Configure serial/lot naming rules | `lot_serial_traceability` |
| Pre-generate serial labels before stock exists | `lot_serial_traceability` |
| Print ZPL / PDF serial stickers | `lot_serial_traceability` |
| BoM “track in assembly” components | `lot_serial_traceability` |
| Single-line assembly + QC on shop floor | `lot_serial_traceability` + `barcode_input` |
| Material conversion consuming assembled units | `lot_serial_traceability` + `custom_manufacture_order` |
| Traceability search by serial / assembly history | `lot_serial_traceability` |
| Warehouse barcode picking (any mode) | `stock_barcode` |
| Operator scans each serial on receipt/delivery/internal | `stock_barcode_manual_serial` |
| Build a box of serials without a transfer | `stock_package_builder` |
| Scan a whole box on a delivery/internal transfer | `stock_barcode_manual_serial` (+ packages from `stock_package_builder`) |
| Warranty on sold serials | `warranty_management` |
| Assign serials to legacy untracked stock | `stock_sn_retrofit` |

---

## Suggested install order (full stack)

1. Ensure addon paths include `abm-common-addons` and `abm-eng-custom-addons`.
2. Install **`custom_manufacture_order`** (pulls manufacturing prerequisites).
3. Install **`lot_serial_traceability`**.
4. Install feature modules as needed:
   - `barcode_input` — shop floor
   - `stock_barcode` → `stock_barcode_manual_serial` — warehouse
   - `stock_package_builder` — packing
   - `warranty_management` — after-sales warranty
5. Optional utilities: `stock_sn_retrofit`, `product_lot_sequence`.

After code changes, upgrade with e.g. `-u lot_serial_traceability,barcode_input,stock_barcode_manual_serial,stock_package_builder`.

---

## Related documentation

| Document | Location | Scope |
|----------|----------|-------|
| Manufacturing process (assembly, QC, labels, conversion) | [`KNOWLEDGE.md`](KNOWLEDGE.md) | End-to-end single-line MO flow |
| Warehouse manual serial & package scan | [`../stock_barcode_manual_serial/KNOWLEDGE.md`](../stock_barcode_manual_serial/KNOWLEDGE.md) | Barcode app behaviour, partial-package rules |
| **This file** | `MODULE_DEPENDENCIES.md` | What to install and why |

---

*Last updated: 2026-07-27 — covers modules in the serial-tracking ecosystem as split from the original `lot_serial_traceability` monolith.*
