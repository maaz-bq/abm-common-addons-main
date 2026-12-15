# Customer Payment Approval — Testing

## Install / upgrade (with demo data)

Demo records load only on a **fresh install with demo data** (`without_demo=False`), or when re-installing the module with demo enabled:

```bash
cd /odoo/odoo-13.0
/odoo/env_gdltest/bin/python3 ./odoo-bin \
  -c /odoo/confs/odoo-13_ael2.conf \
  -d ael_prod_customer_payment3 \
  -i custom_customer_payment_approval \
  --without-demo=False \
  --stop-after-init
```

Upgrade without reloading demo:

```bash
/odoo/env_gdltest/bin/python3 ./odoo-bin \
  -c /odoo/confs/odoo-13_ael2.conf \
  -d ael_prod_customer_payment3 \
  -u custom_multi_invoice_payment,custom_customer_payment_approval \
  --stop-after-init
```

## Automated tests

```bash
cd /odoo/odoo-13.0
/odoo/env_gdltest/bin/python3 ./odoo-bin \
  -c /odoo/confs/odoo-13_ael2.conf \
  -d ael_prod_customer_payment3 \
  --test-enable --stop-after-init \
  -u custom_customer_payment_approval \
  --log-level=test --xmlrpc-port=8099 --no-http
```

| Test module | Covers |
|-------------|--------|
| `test_workflow.py` | Submit → team approve → manager final approve; returns; reject; cancel; resubmit; SMS skip |
| `test_security.py` | Record rules per role; SO cannot team-approve; team cannot final-approve |
| `test_validation.py` | Cheque / bank / cash field rules; submit guards |
| `test_sms_template.py` | Template existence and render smoke tests |
| `test_sop_routing.py` | SOP on customer and vendor create; all three Register Payment wizards produce drafts; transfers and money-receipt context excluded |
| `test_collection_methods.py` | Submit success for cheque, bank transfer, cash-to-company, bank deposit, bKash/Nagad/Other |
| `test_vendor_approval.py` | Vendor payment approval path, vendor advance account, no SMS, supplier posting route |

Preferred demo load (does not require module reinstall):

```bash
/odoo/custom/13.0/db_scripts/run_cpa_demo.sh
```

Search Communication `CPA-QA-`. Full checklist: `/odoo/custom/13.0/db_scripts/CPA_MANUAL_TEST_PLAN.md`

Automated tests **mock** `_finalize_customer_payment()` for most workflow cases so journal posting is not required in CI. **Journal entry creation** must be verified manually (scenario CPA-DEMO-07 below).

---

## Demo users (manual QA)

| Login | Password | Role |
|-------|----------|------|
| `cpa_demo_sales_officer` | `cpa_demo` | Sales Officer |
| `cpa_demo_accounts_team` | `cpa_demo` | Accounts Team |
| `cpa_demo_accounts_manager` | `cpa_demo` | Accounts Manager |

Search payments by **Communication** field: `CPA-DEMO-`.

**Accounting → Customer Collection → All Collection Payments**

---

## Manual scenario matrix

### CPA-DEMO-01 — Draft cheque (happy path)

**Record:** `CPA-DEMO-01 Draft Cheque Ready`  
**Login:** `cpa_demo_sales_officer`

1. Open payment → verify **Journal Items** tab is empty (accounting `draft`).
2. Add **Payment Line** allocation if needed → **Submit for Review**.
3. Expect: `approval_state = Pending Review`, submit SMS in chatter (partner has mobile).

**Login:** `cpa_demo_accounts_team` → **Pending Review** → **Approve**  
**Login:** `cpa_demo_accounts_manager` → **Pending Approval** → **Final Approve**  
Expect: `approval_state = Approved`, accounting `posted`, **Journal Items** populated, approved SMS.

---

### CPA-DEMO-02 — Submit blocked (no credit account)

**Record:** `CPA-DEMO-02 Draft Missing Credit Account`  
**Login:** `cpa_demo_sales_officer`

1. Partner **CPA DEMO Customer No Mobile** has no customer advance / credit account.
2. Click **Submit** → expect validation error about credit account.

---

### CPA-DEMO-03 — Bank transfer method

**Record:** `CPA-DEMO-03 Draft Bank Transfer`  
Verify transfer receipt attachment visible; submit and walk through approval if testing full path.

---

### CPA-DEMO-04 — Mobile banking (bKash)

**Record:** `CPA-DEMO-04 Draft Mobile Banking`  
Verify mobile fields + receipt attachment; submit validates transaction ID.

---

### CPA-DEMO-05 — Cash to company

**Record:** `CPA-DEMO-05 Draft Cash to Company`  
Simple cash path for SO create/edit testing.

---

### CPA-DEMO-06 — Pending review (team actions)

**Record:** `CPA-DEMO-06 Pending Review`  
**Login:** `cpa_demo_accounts_team`

| Action | Expected result |
|--------|-----------------|
| **Approve** | Moves to **Pending Approval** |
| **Return for Correction** | `returned`, **no SMS**, chatter note with reason |
| **Reject** | `rejected`, reject SMS |

Run one branch per fresh DB copy, or duplicate the record before testing destructive actions.

---

### CPA-DEMO-07 — Pending approval (manager + JE)

**Record:** `CPA-DEMO-07 Pending Approval`  
**Login:** `cpa_demo_accounts_manager`

1. **Final Approve** → verify journal entry / move lines created.
2. Or **Return** / **Reject** and confirm same rules as team (no SMS on return).

This is the primary **integration check** for posting logic from `custom_multi_invoice_payment`.

---

### CPA-DEMO-08 — Returned (SO resubmit)

**Record:** `CPA-DEMO-08 Returned by Team`  
**Login:** `cpa_demo_sales_officer`

1. Edit collection fields (allowed in `returned`).
2. **Submit for Review** again → back to **Pending Review**.

---

### CPA-DEMO-09 / 10 — Terminal states

| Record | State | Check |
|--------|-------|-------|
| `CPA-DEMO-09 Rejected` | rejected | No workflow buttons; read-only collection |
| `CPA-DEMO-10 Cancelled` | cancelled | Same |

---

### CPA-DEMO-11 — SMS skipped (no mobile)

**Record:** `CPA-DEMO-11 No Mobile SMS Skip`  
Partner has no mobile → submit succeeds; chatter shows SMS skipped message (no outbound SMS).

---

## SMS configuration

**Customer Collection → Configuration → SMS Templates** (Account Manager group).

Templates: **CPA: Payment Submitted / Approved / Rejected** on `account.payment`.

Requires `sms` module and valid SMS gateway for live delivery; chatter always logs send/skip.

---

## Notes

- Collection payments (`requires_approval=True`) stay accounting **draft** until manager **Final Approve**.
- Every non-transfer `account.payment` created for a customer or supplier now enters the
  SOP, including the Register Payment wizards. Nothing posts on create.
- Supplier payments post through `post()` / `post_payment()` on final approval, not
  through `_finalize_customer_payment()`, whose credit-account rewrite would replace the
  bank line on an outbound entry.
- The payment number (`name`) is reserved on **create**, not on posting, so a draft
  awaiting approval already shows its number. Posting keeps its `if not rec.name` guard,
  so the number never changes. Cancelled or rejected drafts therefore leave gaps in the
  sequence.
- `cpa_skip_approval` (or `from_customer_money_receipt`) in context is the only escape
  hatch, used by `custom_customer_money_receipt`, which runs its own approval flow.
- Paths and DB for this branch: config `/odoo/confs/odoo-13_ael2.conf`, addons
  `/odoo/custom/13.0/abm-common-addons-wt2`, DB `ael_prod_customer_payment3`.
