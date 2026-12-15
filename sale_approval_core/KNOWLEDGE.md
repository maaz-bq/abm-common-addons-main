# Zone-wise Sales Order Approval

Internal reference for the ABM multi-level, zone-scoped sale order approval stack (Odoo 13).

---

## State workflow diagram

```mermaid
stateDiagram-v2
    [*] --> draft : Create SO user creates quotation

    draft --> rsm_approved : RSM Approve\n(assigned region RSM only)
    rsm_approved --> agm_approved : AGM Approve\n(assigned cluster AGM only)
    agm_approved --> approve1 : Audit Approve\n(Confirm SO group)
    approve1 --> sale : Confirm / Validate\n(accounting path)
    sale --> done : Standard Odoo completion

    draft --> cancel : Cancel (existing rules)
    rsm_approved --> cancel : Cancel (existing rules)
    agm_approved --> cancel : Cancel (existing rules)

    note right of draft
        Sales officer edits header/lines
    end note
    note right of rsm_approved
        Assigned RSM or AGM may edit
    end note
    note right of agm_approved
        Assigned AGM may edit
    end note
    note right of approve1
        Accounting Clearance may edit
    end note
```

---

## Module architecture diagram

```mermaid
flowchart TB
    subgraph upstream["Existing ABM stack"]
        SZ[sales_zone\nsale_region_id / sale_cluster_id on SO]
        SD[sales_designation\nRSM/AGM on region & cluster]
        SS[sales_security\nCreate SO, Confirm SO, Accounting Clearance]
        CS[custom_sale / service_ogroni_gdl]
        SMA[sale_multilevel_approval\napprove1 Audit step]
    end

    subgraph approval["Approval modules"]
        CORE[sale_approval_core\nstates, groups, edit policy, ACL, JS]
        RSM[sale_approval_rsm\nRSM approve + record rules]
        AGM[sale_approval_agm\nAGM approve + audit guard + record rules]
        SVC[sale_approval_service\nread ACL for service models]
    end

    SZ --> CORE
    SD --> CORE
    SS --> CORE
    CORE --> RSM
    RSM --> AGM
    CORE --> SMA
    AGM --> SMA
    CORE --> SVC
    CS --> SVC

    CORE -.->|defines| G_RSM[Sales / RSM group]
    CORE -.->|defines| G_AGM[Sales / AGM group]
    RSM -.->|ir.rule| VIS_RSM[SO + lines in own region]
    AGM -.->|ir.rule| VIS_AGM[SO + lines in own cluster]
```

---

## Module responsibilities

| Module | Role |
|--------|------|
| **sale_approval_core** | New states (`rsm_approved`, `agm_approved`), security groups, `rsm_user_id` / `agm_user_id`, `can_*` / `current_user_can_edit`, server-side write guards on SO and SOL, form JS for Edit button, price-unit view attrs for RSM/AGM groups |
| **sale_approval_rsm** | `action_rsm_approve`, RSM Approve button, statusbar, record rules on `sale.order` and `sale.order.line` (region) |
| **sale_approval_agm** | `action_agm_approve`, AGM Approve button, `action_approve` guard (audit only from `agm_approved`), record rules on SO/SOL (cluster), automated tests |
| **sale_multilevel_approval** | Existing audit step: `agm_approved` → `approve1`; confirm path to `sale` / `done` |
| **sale_approval_service** | Optional bridge (auto-install): read-only ACL so RSM/AGM approvers can open service-related SO forms without the Salesman group |

---

## Architecture design decisions

| Decision | Reason |
|----------|--------|
| **Split into core → RSM → AGM modules** | Core holds shared policy; step modules own actions, views, and zone record rules. Install only what you need; easier upgrades and reviews. |
| **New groups: Sales / RSM and Sales / AGM** | Odoo groups grant model access; they do not replace zone assignment. Both are required for approve/edit. |
| **Zone assignment from `sales_designation`** | RSM/AGM come from `sale.region` / `sale.cluster` employee fields. `sales_zone` copies region/cluster onto the SO from the customer. Single source of truth for “who owns this zone”. |
| **Stored `rsm_user_id` / `agm_user_id` on SO** | Related stored fields from zone employees. Used in Python checks without extra ACL hops on region/cluster models. |
| **Approve = group + assigned user** | Prevents any user with RSM/AGM group from approving every order. Only the employee linked to that order’s zone may act. |
| **Record rules in module XML (not GUI)** | Zone visibility is version-controlled and identical across environments. Avoid duplicate/conflicting GUI rules. |
| **Matching record rules on `sale.order.line`** | Form loads lines via the line model. Without line rules, approvers without the Salesman group see empty order lines. |
| **Approvers should not keep Sales / User: Own Documents Only** | Standard salesman record rules OR with zone rules and expose all orders/lines. Dedicated approver groups replace salesman for RSM/AGM logins. |
| **`sale_approval_service` bridge module** | `service_ogroni_gdl` ties `service.schedule` to the SO form; that model ACL was salesman-only. Bridge grants read-only access to RSM/AGM without restoring salesman visibility. |
| **Edit policy in Python (`_user_can_edit_order`) + `write()` on SO/SOL** | UI hiding is not security. Server guards enforce who may change header/lines per state. |
| **JS hides Edit using `current_user_can_edit`** | Better UX: users do not click Edit only to fail on save. Accounting `approve1` behaviour preserved via session flag. |
| **`env.su` bypass on write** | Audit `action_approve` uses `sudo()` for state changes; guards must not block legitimate system writes. |
| **AGM may edit in `rsm_approved`** | Manager often adjusts order after RSM step before their own approval. |
| **Tests use lean users (no salesman group)** | Mirrors production approver accounts and catches record-rule / ACL gaps early. |

---

## End-to-end workflow

### 1. Master data (one-time / ongoing)

1. Configure **sales zones**: customer → cluster → region (via `sales_zone`).
2. Assign **RSM employee** on each `sale.region` and **AGM employee** on each `sale.cluster` (`sales_designation`).
3. Link each employee to a **user** (`hr.employee.user_id`).
4. On **Users → Access Rights**, assign **Sales / RSM** or **Sales / AGM** (not Salesman, unless a deliberate dual role).
5. Sales officers keep **Create SO**; audit team **Confirm SO**; accounting **Accounting Clearance** as today.

### 2. Order creation

1. Create SO user creates a quotation in **draft** (`sales_security.group_create_so`).
2. Customer’s zone fills `sale_cluster_id` and `sale_region_id` on the order.
3. `rsm_user_id` and `agm_user_id` are stored from zone assignments.
4. Only Create SO users may edit header/lines in draft.

### 3. RSM approval

1. Order stays in **draft** until RSM acts (or existing submit flow moves it—RSM approves from draft).
2. Assigned region RSM sees the order (record rule on SO + SOL).
3. **RSM Approve** visible only if `can_rsm_approve` (group + `rsm_user_id == user`).
4. Action sets state to **`rsm_approved`**.
5. Assigned RSM or AGM may edit lines/header (e.g. price) in this state.

### 4. AGM approval

1. Only orders in **`rsm_approved`** are eligible.
2. Assigned cluster AGM sees the order (cluster record rules).
3. **AGM Approve** visible only if `can_agm_approve`.
4. Action sets state to **`agm_approved`**.
5. Assigned AGM may edit in this state.

### 5. Audit and accounting (existing stack)

1. **Audit** (`sale_multilevel_approval`): Confirm SO users run approve from **`agm_approved`** only → **`approve1`**.
2. **`approve1`**: Accounting Clearance users may edit; others cannot.
3. Confirm / validate moves order to **`sale`** / **`done`** per existing `custom_sale` / accounting process.

### 6. Visibility and security summary

| User type | Sees orders | Can approve | Can edit (typical) |
|-----------|-------------|-------------|-------------------|
| Create SO officer | Own workflow / draft creation | — | Draft only |
| RSM (zone-assigned) | Own **region** | Draft → RSM | `draft`*, `rsm_approved` |
| AGM (zone-assigned) | Own **cluster** | RSM → AGM | `rsm_approved`, `agm_approved` |
| Audit (Confirm SO) | Per existing audit rules | AGM → Audit | Per existing audit rules |
| Accounting Clearance | Per existing rules | — | `approve1` |

\*RSM does not edit in draft unless they also have Create SO.

---

## Key fields and actions (quick reference)

| Item | Location |
|------|----------|
| States | `sale_approval_core` — `rsm_approved`, `agm_approved` |
| Zone users on SO | `rsm_user_id`, `agm_user_id` |
| UI flags | `can_rsm_approve`, `can_agm_approve`, `current_user_can_edit` |
| Actions | `action_rsm_approve`, `action_agm_approve`, `action_approve` (audit) |
| Groups | `sale_approval_core.group_sale_rsm`, `group_sale_agm` |
| Record rules | `sale_approval_rsm/security/sale_order_rules.xml`, `sale_approval_agm/security/sale_order_rules.xml` |

---

## Upgrade / install order

```text
sale_approval_core
  → sale_approval_rsm
    → sale_approval_agm
      → sale_multilevel_approval (if not already)
sale_approval_service (auto-install when service_ogroni_gdl present)
```

Example:

```bash
-u sale_approval_core,sale_approval_rsm,sale_approval_agm,sale_approval_service,sales_security
```

After upgrade: hard-refresh browser (JS), re-check user groups (no Salesman on pure approver accounts), verify zone employee ↔ user links.

---

## Tests

Automated tests live in **`sale_approval_agm/tests/`** (workflow, record rules, edit access, line read without salesman group). Run:

```bash
--test-enable --stop-after-init -u sale_approval_agm --test-tags sale_approval_agm
```

---

*Last updated for stack version `13.0.1.0.1` (core / rsm / agm / service).*
