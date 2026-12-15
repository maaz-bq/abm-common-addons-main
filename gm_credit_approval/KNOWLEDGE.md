# GM Credit Approval

Internal reference for the ABM GM credit exception workflow on sale orders (Odoo 13).

This module extends the zone-wise sale order approval stack documented in `sale_approval_core/KNOWLEDGE.md`. Credit limit and credit days checks that originally ran only at **confirm** now also block **Manager (AGM)** and **Audit** approval steps unless the General Manager (GM) has approved a credit exception.

---

## Business workflow diagram

```mermaid
flowchart TD
    SO[Credit sale order in approval pipeline]
    CC{Credit check fails?}
    AGM_REQ[AGM: Request CR Approval]
    GM_LIST[Credit Approval Request list]
    GM_DEC{GM decision}
    APPROVED[credit_approval_state = approved]
    REJECTED[credit_approval_state = rejected]
    AGM_OK[action_agm_approve]
    AUDIT_OK[action_approve]
    CONFIRM_OK[action_confirm / action_validate]

    SO --> CC
    CC -->|No| AGM_OK
    CC -->|Yes| AGM_REQ
    AGM_REQ --> GM_LIST
    GM_LIST --> GM_DEC
    GM_DEC -->|Credit Approve| APPROVED
    GM_DEC -->|Credit Reject| REJECTED
    APPROVED --> AGM_OK
    APPROVED --> AUDIT_OK
    APPROVED --> CONFIRM_OK
    AGM_OK --> AUDIT_OK
    AUDIT_OK --> CONFIRM_OK
    REJECTED --> AGM_REQ
```

---

## Credit approval state diagram

`credit_approval_state` is independent of the sale order pipeline state (`draft`, `rsm_approved`, `agm_approved`, etc.).

```mermaid
stateDiagram-v2
    [*] --> not_requested : Default on credit SO

    not_requested --> waiting : AGM action_request_credit_approval
    rejected --> waiting : AGM re-request after reject
    waiting --> approved : GM action_credit_approve
    waiting --> rejected : GM action_credit_reject

    note right of approved
        Skips credit checks on
        action_agm_approve,
        action_approve,
        action_confirm
    end note
```

| State | Meaning |
|-------|---------|
| `not_requested` | Credit sale; no GM request submitted yet. Not shown in Credit Approval Request list. |
| `waiting` | AGM requested GM review. Appears in Credit Approval Request list. |
| `approved` | GM approved credit exception. Credit checks are skipped for this order. |
| `rejected` | GM rejected the request. Credit checks still apply; AGM may re-request. |

---

## Position in the sale approval pipeline

```mermaid
flowchart LR
    subgraph pipeline["Sale order pipeline states"]
        D[draft]
        R[rsm_approved]
        A[agm_approved]
        P[approve1]
        DN[done]
    end

    subgraph credit["GM credit layer on sale.order"]
        CR[credit_approval_state]
    end

    D --> R
    R --> A
    A --> P
    P --> DN

    R -.->|credit check may block| A
    A -.->|credit check may block| P
    P -.->|credit check at confirm| DN

    CR -.->|approved bypasses checks| R
    CR -.->|approved bypasses checks| A
    CR -.->|approved bypasses checks| P
```

Typical happy path when credit is over limit:

1. Sales officer creates credit SO → `draft`
2. RSM approves → `rsm_approved`
3. AGM tries **Manager Approve** → blocked by credit check
4. AGM clicks **Request CR Approval** → `credit_approval_state = waiting`
5. GM opens **Credit Approval Request** → **Credit Approve** → `approved`
6. AGM **Manager Approve** → `agm_approved`
7. Audit **Approve** → `approve1`
8. Accounting **Validate** / confirm → `done`

---

## Module architecture diagram

```mermaid
flowchart TB
    subgraph upstream["Upstream modules"]
        CS[custom_sale\ncredit fields + _check_credit_sale_constraints]
        CORE[sale_approval_core\nRSM/AGM groups, zone users, write policy]
        RSM[sale_approval_rsm]
        AGM[sale_approval_agm\naction_agm_approve]
        SMA[sale_multilevel_approval\naction_approve audit step]
    end

    subgraph gmcredit["gm_credit_approval"]
        FIELDS[credit_approval_state + audit fields]
        CHECKS[_get_credit_check_errors\n_check_credit_sale_constraints override]
        ACTIONS[request / credit approve / credit reject]
        UI[form buttons + Credit Approval Request menu]
        SEC[group_sale_gm + ACL]
    end

    CS --> CHECKS
    CORE --> ACTIONS
    AGM --> gmcredit
    SMA --> gmcredit
    gmcredit --> FIELDS
    gmcredit --> UI
    gmcredit --> SEC
```

---

## Module responsibilities

| Area | Role |
|------|------|
| **`custom_sale`** | Owns credit fields (`sale_payment_method`, `credit_diff`, `credit_days`, etc.) and base `_check_credit_sale_constraints()` used at confirm. |
| **`sale_approval_agm`** | Manager approval step; `gm_credit_approval` hooks `action_agm_approve` to run credit checks first. |
| **`sale_multilevel_approval`** | Audit approval step; `gm_credit_approval` hooks `action_approve` similarly. |
| **`gm_credit_approval`** | GM group, credit approval state machine, request/approve/reject actions, UI, list menu, tests. |

**Depends on:** `custom_sale`, `sale_approval_agm` (transitively: `sale_approval_rsm`, `sale_multilevel_approval`, `sale_approval_core`, `sales_security`, `sales_zone`, …).

---

## Architecture design decisions

| Decision | Reason |
|----------|--------|
| **Dedicated module `gm_credit_approval`** | Credit exception workflow is optional and distinct from zone approval steps. Keeps `sale_approval_agm` focused on Manager/Audit handoff. |
| **Single `credit_approval_state` field (4 values)** | One source of truth for GM queue and bypass logic. Avoids a separate boolean “requested” flag that can get out of sync. |
| **Extract `_check_credit_sale_constraints()` in `custom_sale`** | Credit rules live in one place. Confirm, AGM approve, and Audit approve all call the same method. |
| **Override `_check_credit_sale_constraints` in `gm_credit_approval`** | Orders with `credit_approval_state == 'approved'` are filtered out before calling `super()`, so GM approval bypasses checks everywhere. |
| **`_get_credit_check_errors()` without raise** | Powers `credit_check_blocked` and button visibility without duplicating validation logic. |
| **Hook via `action_agm_approve` / `action_approve` overrides + `super()`** | Idiomatic Odoo inheritance; no changes to upstream approval modules. |
| **`group_sale_gm` in this module** | GM is only used for credit exceptions today; not mixed into `sale_approval_core` groups. |
| **No restrictive record rule for GM** | GM must see all pending requests across regions. RSM/AGM keep existing zone rules from `sale_approval_rsm` / `sale_approval_agm`. |
| **GM writes use `sudo()` after permission checks** | `sale_approval_core` blocks writes on pipeline states unless `_user_can_edit_order()` passes. GM is not an assigned zone editor; `sudo()` mirrors audit `action_approve` pattern. Real GM user is still stored on `credit_approver_id`. |
| **Filtered `sale.order` menu, not a new model** | Matches ABM pattern (states + menus on SO). Simpler than a separate request entity. |
| **`create="false"` on list + action context** | Credit Approval Request is a work queue, not a creation entry point. |
| **Computed `can_*` buttons** | Same pattern as `can_agm_approve` in `sale_approval_core`: server-side rules drive UI visibility. |
| **Re-use `_is_assigned_agm_user()` for request** | Only the cluster AGM assigned on the order may request GM credit approval. |
| **Not reusing `skip_credit_limit` / `group_credit_limit_approver`** | Legacy path changes `sale_payment_method` to cash and confirms immediately — different business rule. |

---

## Credit check rules

Implemented in `custom_sale._check_credit_sale_constraints()`; skipped when `credit_approval_state == 'approved'`.

Checks apply only when `sale_payment_method == 'credit'`.

### 1. Credit limit

```
amount_total > credit_diff  →  ValidationError
```

`credit_diff` is typically `partner.credit_amount - partner.due_amount` (outstanding balance).

### 2. Credit days (overdue invoices)

If the partner has outstanding balance:

- Find earliest posted customer invoice (`account.move`, `type = out_invoice`) with residual > 0
- If days since `invoice_date_due` exceed `credit_days` on the order → `ValidationError`

### When checks run

| Method | Module | Blocked unless GM approved |
|--------|--------|----------------------------|
| `action_agm_approve` | `gm_credit_approval` → `sale_approval_agm` | Yes |
| `action_approve` | `gm_credit_approval` → `sale_multilevel_approval` | Yes |
| `action_confirm` | `custom_sale` (via `_check_credit_sale_constraints`) | Yes |

---

## Technical workflow

```mermaid
sequenceDiagram
    participant AGM as AGM user
    participant SO as sale.order
    participant GM as GM user
    participant CS as custom_sale checks

    AGM->>SO: action_agm_approve()
    SO->>CS: _check_credit_sale_constraints()
    CS-->>AGM: ValidationError if over limit

    AGM->>SO: action_request_credit_approval()
    Note over SO: credit_approval_state = waiting

    GM->>SO: action_credit_approve()
    Note over SO: sudo write, state = approved

    AGM->>SO: action_agm_approve()
    SO->>SO: skip check (approved)
    SO-->>AGM: state = agm_approved
```

### Key methods (`gm_credit_approval/models/sale_order.py`)

| Method | Who | Effect |
|--------|-----|--------|
| `_get_credit_check_errors()` | Internal / UI | Returns error strings; no exception. |
| `_check_credit_sale_constraints()` | Called before approvals | Skips `approved` orders; delegates rest to `custom_sale`. |
| `action_request_credit_approval()` | Assigned AGM | Sets `waiting`, records request user/date. |
| `action_credit_approve()` | `group_sale_gm` | Sets `approved`, records approver/date (`sudo` write). |
| `action_credit_reject()` | `group_sale_gm` | Sets `rejected`, records approver/date (`sudo` write). |
| `action_agm_approve()` | Override | Credit check → `super()`. |
| `action_approve()` | Override | Credit check → `super()`. |

### Computed fields

| Field | Purpose |
|-------|---------|
| `credit_check_blocked` | True when `_get_credit_check_errors()` is non-empty. |
| `can_request_credit_approval` | AGM + assigned cluster + credit blocked + `not_requested`/`rejected` + not done/cancel. |
| `can_credit_approve` / `can_credit_reject` | GM + `waiting`. |

---

## Security model

### Group

| XML ID | Name | Purpose |
|--------|------|---------|
| `gm_credit_approval.group_sale_gm` | Sales / GM | Approve or reject credit exceptions. |

Assign on **Settings → Users → Access Rights** (Sales category).

### Access

`security/ir.model.access.csv` grants `sale.order` and `sale.order.line` read/write for GM (no create/unlink).

### Visibility (Credit Approval Request list)

Inherited from existing zone record rules:

| Role | Sees in list |
|------|----------------|
| **RSM** | Orders in own region (`sale_approval_rsm`) |
| **AGM** | Orders in own cluster (`sale_approval_agm`) |
| **GM** | All waiting credit requests (no zone rule) |
| **Others** | Per their existing SO access + domain filter |

List domain:

```python
[('credit_approval_state', '=', 'waiting'),
 ('sale_payment_method', '=', 'credit')]
```

---

## UI and navigation

### Form buttons (sale order header)

| Button | Visible when | Group / rule |
|--------|----------------|--------------|
| **Request CR Approval** | `can_request_credit_approval` | Assigned AGM |
| **Credit Approve** | `can_credit_approve` | GM |
| **Credit Reject** | `can_credit_reject` | GM |

Credit approval status and audit fields appear below **Customer** when `sale_payment_method == 'credit'`.

### Menu path

**Sales Management → Orders → Credit Approval Request**

(Technical parent: `sale.sale_order_menu`; root label may be “Sales Management” via `custom_stock`.)

- List: custom tree with GM row buttons
- Create disabled: `create="false"` on tree, `{'create': False}` on action

---

## Data fields on `sale.order`

| Field | Type | Notes |
|-------|------|-------|
| `credit_approval_state` | Selection | `not_requested`, `waiting`, `approved`, `rejected`; tracked in chatter |
| `credit_request_user_id` | Many2one → `res.users` | Set on request |
| `credit_request_date` | Datetime | Set on request |
| `credit_approver_id` | Many2one → `res.users` | Set on GM approve/reject |
| `credit_approval_date` | Datetime | Set on GM approve/reject |

---

## Setup checklist

1. Install / upgrade **`gm_credit_approval`**.
2. Assign **Sales / GM** to General Manager users.
3. Ensure **Sales / AGM** users are linked to cluster employees (`sales_designation` + `hr.employee.user_id`) — required for **Request CR Approval**.
4. Credit customers must have `payment_method = credit` on partner; orders use `sale_payment_method = credit`.
5. Existing zone approval flow (RSM → Manager → Audit → Validate) must be in place.

---

## Tests

Location: `gm_credit_approval/tests/`

Run:

```bash
./odoo-13.0/odoo-bin -c odoo13_ael.conf -d <db> --test-enable --stop-after-init \
  --test-tags=gm_credit_approval
```

| File | Coverage |
|------|----------|
| `test_credit_checks.py` | Block/pass credit checks on AGM/Audit approve; bypass when approved |
| `test_credit_approval_workflow.py` | Request, GM approve/reject, guards, full pipeline |
| `test_credit_approval_visibility.py` | RSM / AGM / GM list visibility via record rules |

Fixtures extend `sale_approval_agm.tests.common.SaleApprovalCommon` with `user_gm` and credit partner helpers.

**Note:** Tests that expect `ValidationError` during `action_agm_approve` use a nested DB savepoint so the failed call does not roll back prior pipeline state (e.g. RSM approval).

---

## Related legacy feature (not used by this module)

`custom_sale` still has **Skip Credit Limit** (`skip_credit_limit` button) for `group_credit_limit_approver`. That flow sets payment to cash and confirms — it is separate from the GM credit exception workflow.

---

## Out of scope (current version)

- Resetting `credit_approval_state` when `amount_total` or `partner_id` changes after GM approval
- Custom chatter templates beyond `tracking=True` on `credit_approval_state`
- Overdue-invoice-only test fixtures (heavier `account.move` setup)

---

## File map

```
gm_credit_approval/
├── KNOWLEDGE.md
├── __manifest__.py
├── models/
│   └── sale_order.py          # fields, checks, actions, approval hooks
├── security/
│   ├── groups.xml             # group_sale_gm
│   └── ir.model.access.csv
├── views/
│   ├── sale_order_views.xml   # form buttons + status fields
│   └── credit_approval_menus.xml
└── tests/
    ├── common.py
    ├── test_credit_checks.py
    ├── test_credit_approval_workflow.py
    └── test_credit_approval_visibility.py
```

**Related change in `custom_sale`:** `inherited_sale_order_inherit_custom_sale.py` — `_check_credit_sale_constraints()` extracted from `action_confirm`.
