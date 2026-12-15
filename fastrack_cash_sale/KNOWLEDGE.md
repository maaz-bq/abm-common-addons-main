# Cash Sale Fast Track

Internal reference for the ABM cash fast-track validation workflow on sale orders (Odoo 13).

This module lets counter staff **skip the multi-level approval pipeline** (RSM → AGM → Audit → Accounting) for **cash sales** when the customer passes the same **credit limit** and **credit days** standing checks used elsewhere in the stack. It extends the zone-wise approval pipeline documented in `sale_approval_core/KNOWLEDGE.md` and shares credit validation with `custom_sale` and `gm_credit_approval`.

---

## Business problem

Walk-in customers paying **cash in hand** should not wait for RSM, Manager, Audit, and Accounting clearance. The normal pipeline (`draft` → `rsm_approved` → `agm_approved` → `approve1` → `done`) is appropriate for credit risk review but is too slow for low-risk cash transactions.

**Constraint:** Fast-track must still enforce financial standing (credit limit headroom and overdue receivables), not only “zero balance”.

---

## Main workflow diagram

```mermaid
flowchart TD
    START[Sales officer creates SO in draft]
    PARTNER[Select customer — payment defaults from partner]
    PAYMENT[Set Payment for this Order = Cash]
    LINES[Add order lines]
    CHECKS{_get_credit_standing_errors empty?}

    START --> PARTNER --> PAYMENT --> LINES --> CHECKS

    CHECKS -->|No — over limit or overdue| NORMAL[Use normal approval pipeline\nRSM → AGM → Audit → Accounting]
    CHECKS -->|Yes| ELIGIBLE{Draft + cash +\nuser has Cash Fast Track group?}

    ELIGIBLE -->|No| NORMAL
    ELIGIBLE -->|Yes| BUTTON[Cash Fast Track Validate button visible]
    BUTTON --> CONFIRM{User confirms dialog}
    CONFIRM --> ACTION[action_cash_fast_track_validate]
    ACTION --> AUDIT[Write approval_bypassed + chatter]
    AUDIT --> DONE[action_confirm → state = done]

    NORMAL --> RSM[RSM Approve]
    RSM --> AGM[Manager Approve]
    AGM --> AUDIT_STEP[Audit Approve]
    AUDIT_STEP --> ACCT[Accounting Validate]
    ACCT --> DONE2[done]
```

---

## Eligibility decision diagram

Fast-track is **not** automatic. All conditions must be true.

```mermaid
flowchart LR
    subgraph gates["Eligibility gates"]
        G1[state == draft]
        G2[sale_payment_method == cash]
        G3[amount_total <= credit_diff]
        G4[No overdue unpaid invoice\nbeyond credit_days]
        G5[User in Sales / Cash Fast Track group]
    end

    G1 --> G2 --> G3 --> G4 --> G5 --> OK[can_cash_fast_track_validate = True]
```

| Check | Implementation | Notes |
|-------|----------------|-------|
| Draft only | `_is_cash_fast_track_eligible()` | After submit, normal pipeline applies |
| Cash for this order | `sale_payment_method == 'cash'` | Per-order override; partner master unchanged |
| Credit limit | `amount_total <= credit_diff` | Via `_get_credit_standing_errors()` |
| Credit days | Earliest unpaid invoice vs `credit_days` | Only when `partner_balance_amt > 0` |
| Security group | `fastrack_cash_sale.group_cash_fast_track` | Not all Create SO users by default |

**Removed rule (v1):** `partner_balance_amt <= 0` — replaced by full credit standing checks so customers with receivable but good standing can still fast-track when paying cash.

---

## Position in the approval pipeline

```mermaid
stateDiagram-v2
    [*] --> draft : Create SO

    draft --> rsm_approved : RSM Approve\n(normal path)
    draft --> done : Cash Fast Track Validate\n(bypass path)

    rsm_approved --> agm_approved : Manager Approve
    agm_approved --> approve1 : Audit Approve
    approve1 --> done : Accounting Validate

    note right of draft
        Fast-track only from draft.
        RSM Approve hidden when
        can_cash_fast_track_validate.
    end note

    note right of done
        approval_bypassed = True
        when fast-track used
    end note
```

---

## Module architecture diagram

```mermaid
flowchart TB
    subgraph upstream["Upstream / shared"]
        CS[custom_sale\nsale_payment_method, credit fields\n_get_credit_standing_errors\n_check_credit_sale_constraints]
        CORE[sale_approval_core\nRSM/AGM states, edit policy]
        RSM[sale_approval_rsm]
        AGM[sale_approval_agm]
        SMA[sale_multilevel_approval\nAudit approve1]
        SS[sales_security\nCreate SO, Accounting Clearance]
        GMCA[gm_credit_approval\nGM credit exception — optional]
    end

    subgraph fastrack["fastrack_cash_sale"]
        FT[action_cash_fast_track_validate]
        ELIG[_is_cash_fast_track_eligible]
        UI[Payment for this Order field\nCash Fast Track Validate button]
        SEC[group_cash_fast_track]
        AUDIT[approval_bypassed fields + chatter]
    end

    CS --> ELIG
    CS --> GMCA
    CORE --> RSM --> AGM --> SMA
    SS --> CORE
    AGM --> FT
    FT --> ELIG
    FT --> CS
    UI --> FT
    SEC --> FT
    FT --> AUDIT
```

---

## Module responsibilities

| Module | Role in fast-track |
|--------|-------------------|
| **fastrack_cash_sale** | Per-order cash payment UI, eligibility, `action_cash_fast_track_validate`, audit fields, security group, tests |
| **custom_sale** | Owns `_get_credit_standing_errors()` — single source for limit + days logic |
| **sale_approval_agm** | Dependency: full approval stack through AGM step |
| **sale_approval_rsm** | RSM Approve button hidden when fast-track is available |
| **gm_credit_approval** | Delegates `_get_credit_check_errors()` to shared helper (credit sales only) |

---

## Design decisions

| Decision | Reason |
|----------|--------|
| **Dedicated module `fastrack_cash_sale`** | Isolates bypass policy from `custom_sale` and approval modules; install/upgrade independently |
| **Per-order `sale_payment_method` editable in draft** | Partner `payment_method` is master data; counter must mark “paying cash today” without editing the customer |
| **Label “Payment for this Order” (Cash / Credit)** | Clearer than legacy “Is Credit Check? No/Yes” |
| **Shared `_get_credit_standing_errors()` in `custom_sale`** | One implementation for confirm, GM credit UI, and fast-track eligibility — avoids drift |
| **Payment-method agnostic helper** | Fast-track calls the same limit/days logic as credit sales; wrapper methods decide *when* to apply |
| **Comment out old logic instead of delete** | Safe fallback during rollout; old `_check_credit_sale_constraints` and GM `_get_credit_check_errors` bodies preserved in comments |
| **Dedicated group `Sales / Cash Fast Track`** | Bypass is a privileged action; not granted to every Create SO user |
| **Explicit button + confirm dialog** | Visible audit trail; no silent auto-bypass inside `action_confirm` |
| **`sudo()` on bypass write and chatter** | Territory record rules on Create SO users must not block legitimate bypass metadata (same pattern as `gm_credit_approval`) |
| **Hide RSM Approve when fast-track eligible** | Avoids two competing actions on the same draft order |
| **`approval_bypassed` audit fields** | Reporting and compliance: who bypassed, when |
| **Re-check eligibility in Python on action** | UI `attrs` alone is not security |
| **Tests in `fastrack_cash_sale/tests/`** | Workflow, permissions, credit limit gate, pipeline bypass |

---

## Changes in other modules

### `custom_sale`

**File:** `models/inherited_sale_order_inherit_custom_sale.py`

| Change | Description |
|--------|-------------|
| **Added** `_get_credit_standing_errors()` | Returns list of error strings for credit limit and credit days violations. Does not raise. Ignores `sale_payment_method`. |
| **Refactored** `_check_credit_sale_constraints()` | For credit orders only: calls `_get_credit_standing_errors()` and raises `ValidationError` on first error. |
| **Preserved** | Previous `_check_credit_sale_constraints` body **commented out** below new implementation for fallback. |

**Credit standing rules (shared):**

1. **Credit limit:** `amount_total > credit_diff` → error
2. **Credit days:** If `partner_balance_amt > 0`, find earliest posted unpaid customer invoice; if days overdue > `credit_days` → error

### `gm_credit_approval`

**File:** `models/sale_order.py`

| Change | Description |
|--------|-------------|
| **Refactored** `_get_credit_check_errors()` | For credit orders (and not GM-approved): returns `self._get_credit_standing_errors()` from `custom_sale`. |
| **Preserved** | Previous duplicated limit/days logic **commented out** for fallback. |
| **Unchanged** | `_check_credit_sale_constraints()` override still filters out `credit_approval_state == 'approved'` before calling `super()`. |

**Relationship:** GM credit approval applies to **credit** sales in the approval pipeline. Cash fast-track does **not** use `credit_approval_state`; it uses the same standing helper directly.

---

## Key fields and actions

| Item | Location | Purpose |
|------|----------|---------|
| `sale_payment_method` | `custom_sale` / relabeled in `fastrack_cash_sale` view | Per-order Cash vs Credit |
| `can_cash_fast_track_validate` | `fastrack_cash_sale` | Button visibility |
| `approval_bypassed` | `fastrack_cash_sale` | True after fast-track |
| `approval_bypass_user_id` | `fastrack_cash_sale` | Who validated |
| `approval_bypass_date` | `fastrack_cash_sale` | When validated |
| `_get_credit_standing_errors()` | `custom_sale` | Shared credit standing check |
| `_is_cash_fast_track_eligible()` | `fastrack_cash_sale` | Policy gate |
| `action_cash_fast_track_validate()` | `fastrack_cash_sale` | Bypass + confirm |

---

## Security

| Group | XML ID | Capability |
|-------|--------|------------|
| Sales / Cash Fast Track | `fastrack_cash_sale.group_cash_fast_track` | See and run **Cash Fast Track Validate** |

Assign via **Settings → Users → Access Rights**.

Server-side checks in `action_cash_fast_track_validate()`:

1. `_is_cash_fast_track_eligible()`
2. User has `group_cash_fast_track`

---

## End-to-end user workflow (counter)

1. **Create SO** (Create SO group) — quotation in `draft`.
2. **Select customer** — `sale_payment_method` defaults from `partner_id.payment_method`.
3. **Set Payment for this Order → Cash** if customer is paying cash today (even if partner is normally credit).
4. **Add lines** — ensure order total is within `credit_diff` and customer is not overdue per credit days.
5. **Cash Fast Track Validate** — visible if eligible and user has the group; confirm dialog.
6. Order moves to **`done`** with `approval_bypassed = True` and chatter message.

If not eligible (over limit, overdue, or credit payment type), use the normal path: RSM → Manager → Audit → Accounting Validate.

---

## Comparison with related features

| Feature | Module | Purpose | Relation to fast-track |
|---------|--------|---------|------------------------|
| **Skip Credit Limit** | `custom_sale` | Sets payment to cash and confirms; `group_credit_limit_approver` | Legacy; bypasses credit checks, not approval pipeline — **do not reuse** |
| **GM Credit Approval** | `gm_credit_approval` | GM exception for **credit** sales over limit | Separate workflow; shares `_get_credit_standing_errors()` |
| **Normal approval** | `sale_approval_*` | Zone-scoped RSM/AGM/Audit | Default path when fast-track not used or not eligible |

---

## Install / upgrade

```text
custom_sale (with _get_credit_standing_errors)
  → sale_approval_core → sale_approval_rsm → sale_approval_agm
    → fastrack_cash_sale
gm_credit_approval (optional; should be upgraded if installed)
```

```bash
-u custom_sale,gm_credit_approval,fastrack_cash_sale
```

---

## Automated tests

Tests live in **`fastrack_cash_sale/tests/`**:

| Test | Covers |
|------|--------|
| `test_credit_partner_cash_order_is_eligible` | Credit customer, cash order, within limit |
| `test_credit_payment_method_not_eligible` | Credit payment type blocks fast-track |
| `test_over_credit_limit_blocks_eligibility` | `amount_total > credit_diff` |
| `test_within_credit_limit_is_eligible` | Within limit passes |
| `test_can_fast_track_only_with_group` | Group required for button flag |
| `test_fast_track_raises_without_group` | `AccessError` without group |
| `test_fast_track_raises_when_not_eligible` | `UserError` when not eligible |
| `test_fast_track_validate_bypasses_approval_pipeline` | `draft` → `done`, audit fields set |
| `test_rsm_approve_hidden_when_fast_track_eligible` | UX: RSM hidden for fast-track user |

```bash
--test-enable --stop-after-init -u fastrack_cash_sale --test-tags fastrack_cash_sale
```

---

## Related documentation

- `sale_approval_core/KNOWLEDGE.md` — Multi-level approval pipeline
- `gm_credit_approval/KNOWLEDGE.md` — GM credit exception workflow
