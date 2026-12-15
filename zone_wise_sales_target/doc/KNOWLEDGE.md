# Zone Wise Sales Target — Knowledge Base

Module path: `/odoo/custom/13.0/abm-common-addons/zone_wise_sales_target`

This document describes the architecture, design decisions, and end-to-end workflow of the **Zone Wise Sales Target** module for Odoo 13.

---

## 1. High-level architecture

```mermaid
flowchart TB
    subgraph UI["UI layer"]
        MEN["Sales Management → Zone Wise Sales Targets"]
        TF["sales.zone.target form / tree"]
        ZV["Zone forms (Territory … Cluster)\nTargets & Achievement tab"]
        RP["Reporting: lines by zone / salesperson"]
    end

    subgraph Core["Core models"]
        TGT["sales.zone.target\n(header + workflow)"]
        LINE["sales.zone.target.line\n(leaf territory lines)"]
        MIX["sales.zone.target.zone.mixin\n(abstract rollup on zones)"]
    end

    subgraph Source["Source data (read-only)"]
        INV["account.move\nposted out_invoice"]
        PAY["account.payment\nposted inbound customer"]
        PTN["res.partner\nsale_territory_id"]
        ZH["sales_zone hierarchy\nTerritory → Area → Region → Division → Cluster"]
    end

    subgraph Jobs["Refresh"]
        BTN["Manual: Refresh Achievement button"]
        CRON["Nightly cron: _cron_refresh_active"]
    end

    MEN --> TF
    TF --> TGT
    TGT --> LINE
    ZV --> MIX
    MIX --> LINE
    RP --> LINE

    LINE -->|GROUP BY sale_territory_id| INV
    LINE -->|GROUP BY sale_territory_id| PAY
    INV --> PTN
    PAY --> PTN
    PTN --> ZH
    LINE --> ZH

    BTN --> LINE
    CRON --> LINE
```

**Roles**

| Model | Responsibility |
|---|---|
| `sales.zone.target` | Period header, target type (sales / collection), state machine, totals, chatter |
| `sales.zone.target.line` | One row per **Sales Territory** (leaf zone); stores target + computed achievement |
| `sales.zone.target.zone.mixin` | On-demand rollup on Territory / Area / Region / Division / Cluster forms |
| `sales.zone.target.reopen.wizard` | Audited reopen of closed targets |

---

## 2. Target lifecycle (state machine)

```mermaid
stateDiagram-v2
    [*] --> Draft

    Draft --> Active: Confirm\n(lines required, positive amounts,\nno overlap with other active)
    Draft --> Cancelled: Cancel

    Active --> Closed: Close
    Active --> Cancelled: Cancel

    Cancelled --> Draft: Reset to Draft

    Closed --> Draft: Reopen wizard\n(mandatory reason + chatter audit)

    note right of Active
        Achievement refreshed on confirm,
        manual refresh, and nightly cron
    end note

    note right of Closed
        Cannot Cancel from Closed.
        Use Reopen, not Reset to Draft.
    end note
```

---

## 3. Achievement computation flow

```mermaid
sequenceDiagram
    participant User
    participant Target as sales.zone.target
    participant Line as sales.zone.target.line
    participant DB as PostgreSQL

    User->>Target: Confirm / Refresh Achievement
    Target->>Line: _recompute_achievement()

    Note over Line: Group lines by (target_type, date_start, date_end)

    alt Sales target
        Line->>DB: SUM(amount_total) FROM posted out_invoice<br/>JOIN partner ON sale_territory_id<br/>WHERE invoice_date in period
    else Collection target
        Line->>DB: SUM(amount) FROM posted inbound customer payment<br/>JOIN partner ON sale_territory_id<br/>WHERE payment_date in period
    end

    DB-->>Line: achievement per territory
    Line->>Line: write achievement_amount, last_refresh_at
    Target->>Target: update last_refresh_at, recompute totals
```

---

## 4. Zone hierarchy rollup

Targets are **entered at the leaf** (Sales Territory). Parent zones never hold separate target rows; they **sum child lines** that belong under them.

```mermaid
flowchart BT
    CL["Cluster"]
    DV["Division"]
    RG["Region"]
    AR["Area"]
    TR["Territory (leaf)\n← target line lives here"]

    TR --> AR
    AR --> RG
    RG --> DV
    DV --> CL

    LINE["sales.zone.target.line\nleaf_zone_id + stored ancestors\n(sale_area_id … sale_cluster_id)"]

    LINE --> TR

    MIX["Zone mixin on each level\nfilters lines by ancestor field\nand sums target / achievement"]

    CL --- MIX
    DV --- MIX
    RG --- MIX
    AR --- MIX
    TR --- MIX
```

**Active period resolution:** the mixin picks the **active** sales and collection targets whose date range contains **today** (most recent `date_start` if multiple — overlap guard should prevent this).

---

## 5. Architecture design decisions

| Decision | Reason |
|---|---|
| **Leaf zone = Sales Territory only** | V1 keeps one clear grain for targets and SQL; avoids double-counting when rolling up. |
| **Separate Sales vs Collection target headers** | Different KPIs, different source documents (invoices vs payments), independent active periods. |
| **Achievement via batched SQL, not ORM loops** | One `GROUP BY sale_territory_id` query per (type, period) bucket — fast for many territories. |
| **Sales achievement = posted `out_invoice` totals** | Matches invoiced revenue; uses `invoice_date` and partner’s `sale_territory_id`. |
| **Collection achievement = posted inbound customer payments** | Matches cash collected; uses `payment_date` and same territory on partner. |
| **Stored related fields on lines** (`sale_area_id`, `state`, `date_start`, …) | Enables reporting, grouping, and domain filters without joining the header every time. |
| **No triggers on SO / invoice / payment** | Avoids heavy writes on every accounting post; refresh is explicit + nightly cron. |
| **Overlap constraint only for `active` targets** | Drafts can be prepared in parallel; history (closed/cancelled) stays valid. |
| **Pre-flight overlap check on confirm** | Prevents a draft from briefly becoming `active` when constraint rollback is unreliable (e.g. tests). |
| **Zone rollup via abstract mixin, not stored aggregates** | Single source of truth on lines; zone forms always reflect latest achievement after refresh. |
| **Reopen wizard for closed → draft** | Accidental closes need audit trail; generic “reset to draft” is limited to **cancelled** only. |
| **Chatter snapshot on reopen** | Per-territory target/achievement table frozen at reopen time for accountability. |
| **Dedicated progressbar host fields** | Odoo 13 merges duplicate field nodes in a view; separate Float fields keep monetary amounts readable. |
| **Menu under `sale.sale_menu_root` (Sales Management)** | Fits existing sales navigation; no extra top-level app menu. |
| **User vs Manager security groups** | Users view targets/lines; managers confirm, close, refresh, reopen, configure. |
| **Achievement Dashboard wizard built but menu hidden** | Feature exists in code for future use; not exposed until finalized. |

---

## 6. Workflow description

### 6.1 Setup and access

1. Install module `zone_wise_sales_target` (depends on `sale`, `account`, `mail`, `hr`, `sales_zone`, `sales_designation`).
2. Assign **Zone Sales Target / User** or **Manager** group.
3. Open **Sales Management → Zone Wise Sales Targets**.

### 6.2 Creating a target period

1. Manager creates a **Sales Target** or **Collection Target** (filtered menus set `default_target_type`).
2. Header gets sequence reference `ZST/YYYY/#####`, date range, company.
3. Manager adds **lines**: one row per **Sales Territory**, with **Target Amount** and related **Sales Officer** (from territory).
4. Header totals (target, achievement, variance) compute from lines.

### 6.3 Activation

1. **Confirm** (draft → active):
   - At least one line required.
   - Every line must have target amount &gt; 0.
   - No other **active** target of the **same type** may overlap the date range in the same company.
   - Achievement is computed immediately; `last_refresh_at` is set.

### 6.4 During the active period

1. **Achievement updates** when:
   - User clicks **Refresh Achievement** on the target form, or
   - Nightly cron runs `_cron_refresh_active` on all lines whose header is `active`.
2. Posted invoices (sales) or payments (collection) in the period, for customers linked to a territory, increase that line’s `achievement_amount`.
3. **Variance** = target − achievement (header and line level).

### 6.5 Monitoring from zone forms

1. Open any **Territory, Area, Region, Division, or Cluster**.
2. **Targets & Achievement** tab shows rolled-up sales and collection target, achievement, variance, and progress bars for the **current active period**.
3. Smart button opens underlying **target lines** for that zone.

### 6.6 Reporting

- **Target Lines by Zone** — pivot/graph/tree grouped by area, region, etc.
- **Target Lines by Salesperson** — grouped by responsible employee on the line.

### 6.7 Closing and corrections

| From state | Action | Result |
|---|---|---|
| Active | **Close** | Frozen as closed; no further achievement expectation for operations |
| Active / Draft | **Cancel** | Cancelled (not allowed from Closed) |
| Cancelled | **Reset to Draft** | Back to draft for re-editing |
| Closed | **Reopen** (wizard + reason) | Closed → Draft; chatter audit with territory snapshot |

After reopen, manager edits if needed and **Confirms** again; achievement refreshes from live data.

### 6.8 Deletion rules

- Targets can be **deleted** only in **draft** or **cancelled** state.

---

## 7. File map (implementation reference)

```
zone_wise_sales_target/
├── models/
│   ├── sales_zone_target.py          # Header, workflow, totals
│   ├── sales_zone_target_line.py     # Lines, SQL achievement, cron
│   ├── sales_zone_target_zone_mixin.py
│   └── sale_{territory,area,region,division,cluster}.py
├── wizards/
│   ├── reopen_wizard.py
│   └── achievement_dashboard_wizard.py   # not menu-exposed
├── views/
│   ├── sales_zone_target_views.xml
│   ├── sales_zone_target_line_views.xml
│   ├── sale_*_views.xml              # zone form inherits
│   └── menu_views.xml
├── data/
│   ├── ir_sequence.xml
│   └── ir_cron.xml
├── security/
│   ├── zone_wise_sales_target_security.xml
│   └── ir.model.access.csv
└── tests/
```

---

## 8. Operational notes

- **Partner territory** must be set on customers for achievement to attribute correctly (`res.partner.sale_territory_id`).
- **Area-level SQL tests** require the full ancestor chain on partners (territory → area → region → …).
- **Refresh is idempotent** — safe to run cron and manual refresh repeatedly.
- **Cancelled targets** skip achievement recompute.

---

*Last updated: module V1 (`13.0.1.0.0`)*
