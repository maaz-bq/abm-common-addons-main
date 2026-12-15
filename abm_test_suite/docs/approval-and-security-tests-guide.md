# Sale Order Approval & GM Credit Tests — User Guide

This guide is for **QA, business analysts, and developers** who need to run automated checks on **who can see, edit, and approve sale orders** — including the **GM credit exception** path — without reading Python code.

---

## What problem do these tests solve?

When someone changes security groups, access rights, record rules, or approval buttons in Odoo, it is easy to break production behaviour silently (for example: an RSM sees no orders, an officer can edit after submit, or a credit sale confirms without GM approval).

These tests **replay the expected rules in a test database** and **fail loudly** if anything drifted.

They cover two related areas:

| Area | Business meaning | Test tag |
|------|------------------|----------|
| **Multilevel SO approval** | Draft → RSM → Manager (AGM) → Audit → Accounting clearance | `sale_approval` |
| **GM credit approval** | When a **credit** sale fails credit checks, AGM requests an exception; **GM** must approve before the order can continue | `gm_credit_approval` |

Stock/delivery/invoice tests are separate — use tag `sale_flow` (see [how-to-run-tests.md](how-to-run-tests.md)).

---

## Before you run anything

1. **Use a copy of your ABM database**, not live production (tests create users, partners, and sale orders).
2. **Addons path** must include `abm-common-addons-wt8` (same as your normal Odoo config).
3. **Install or update** the test module once on that database:
   - Module name: **`abm_test_suite`**
   - It pulls in approval modules: `sale_approval_*`, `sales_security`, `gm_credit_approval`, etc.
4. **Python**: use your project venv (example: `/odoo/env_gdltest/bin/python`).
5. **Config**: example `/odoo/odoo-13_ael8.conf` — replace `-d YOUR_DATABASE` with your DB name.

---

## How to run the tests

### Option A — Approval + GM credit only (fastest for security changes)

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  --config=/odoo/odoo-13_ael8.conf \
  -d YOUR_DATABASE \
  -u abm_test_suite \
  --test-enable --stop-after-init \
  --test-tags=sale_approval,gm_credit_approval \
  --http-port=18018 \
  --logfile=/tmp/abm_approval_tests.log
```

### Option B — Everything in ABM test suite (sales + approval + GM credit)

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  --config=/odoo/odoo-13_ael8.conf \
  -d YOUR_DATABASE \
  -u abm_test_suite \
  --test-enable --stop-after-init \
  --test-tags=abm_test_suite \
  --http-port=18018 \
  --logfile=/tmp/abm_all_tests.log
```

### Option C — Only GM credit workflow

```bash
--test-tags=gm_credit_approval
```

**First time** on a database, you can use `-i abm_test_suite` instead of `-u abm_test_suite`. After that, prefer `-u` when you change test code.

---

## How to know if you passed or failed

### Passed

Open the log file (or terminal output) and look for:

```text
Ran NN tests in ...
```

with **NN greater than zero**, and **no** summary like:

```text
Module abm_test_suite: X failures, Y errors
```

Odoo also exits with a non-zero code on failure (useful in CI).

### False pass — zero tests (important)

If you only see:

```text
Starting post tests
All post-tested in 0.00s, 0 queries
```

**nothing ran.** On Odoo 13, `--test-enable` alone defaults to tag **`+standard`**, which does **not** include ABM tests. You must pass **`--test-tags=abm_test_suite`** (or `sale_approval`, `gm_credit_approval`) **and** **`-u abm_test_suite`** on the same command. See [troubleshooting-failures.md](troubleshooting-failures.md#log-says-all-post-tested-in-000s-0-queries-no-tests-ran).

### Failed

You will see a block naming the **test method** and an **AssertionError**, **AccessError**, or **UserError** that did not match what the test expected.

Example pattern:

```text
FAIL: TestGmCreditApprovalWorkflow.test_gm_approve_unblocks_agm_and_full_pipeline_to_approve1
...
AssertionError: 'draft' != 'agm_approved'
```

**What to do:**

1. Note the **test class and method name** (e.g. `test_officer_blocked_after_rsm_approved_write`).
2. Open [test-scenarios.md](test-scenarios.md) sections **I** (approval) and **J** (GM credit) for the business meaning.
3. If you changed security XML or Python guards, compare with the modules listed in [README.md](README.md).
4. For deeper debugging, see [troubleshooting-failures.md](troubleshooting-failures.md).

---

## What each group of tests checks (plain language)

### 1. Security contract (`test_security_contract.py`)

**Tag:** `sale_approval`

**Purpose:** Locks the **structure** of security — not one user story, but the “wiring diagram”.

| Check | What you expect in production |
|-------|-------------------------------|
| Groups exist | Sales / RSM, AGM, Approval Support, Create SO, Confirm SO, Accounting Clearance, Sales / GM |
| Access rights (ACL) | Each group has the correct read/write/create/delete on `sale.order` and `sale.order.line` |
| Record rules | RSM sees only their **region**; AGM only their **cluster**; Create SO only their **territory**; Approval Support sees **all** orders |
| States | Order states include `rsm_approved`, `agm_approved`, `approve1` |

**When it fails:** Someone changed `security/*.xml` or removed a group — fix XML or update the test matrix intentionally after sign-off.

---

### 2. Approval workflow & edit access (`test_workflow_and_access.py`)

**Tag:** `sale_approval`

**Purpose:** Confirms **behaviour** matches policy.

| Scenario | Expected behaviour |
|----------|-------------------|
| Full pipeline | Draft → RSM approve → AGM approve → Audit → `approve1` |
| Wrong user | Officer cannot RSM-approve; unassigned RSM cannot approve; RSM cannot AGM-approve |
| Visibility | RSM does not see another region’s order; support sees all and can approve both steps |
| Editing | Officer edits in **draft** only; RSM/AGM edit only in allowed states; accounting edits in **approve1**; writes raise **AccessError** when blocked |

**When it fails:** Logic in `sale_approval_core`, `sale_approval_rsm`, `sale_approval_agm`, or `sales_security` likely changed.

---

### 3. GM credit workflow (`tests/gm_credit_approval/test_workflow.py`)

**Tag:** `gm_credit_approval`

**Purpose:** Credit sales that **fail** standing credit checks must go through **GM** before AGM can complete manager approval.

| Scenario | Expected behaviour |
|----------|-------------------|
| Over credit limit | AGM **cannot** `action_agm_approve` until credit is resolved; `can_request_credit_approval` is true |
| Request | Assigned AGM sets state to **Waiting for GM**, stamps requester and date |
| GM approve | GM sets credit to **Approved**; then AGM can approve SO to `agm_approved`; audit can reach `approve1` |
| GM reject | Credit **Rejected**; AGM can **request again** |
| Within limit | No GM path; AGM approves directly to `agm_approved` |
| Security | Only **Sales / GM** can approve/reject waiting requests; only **assigned AGM** can request |

**When it fails:** Check `gm_credit_approval` and credit check logic on `sale.order` (often tied to `custom_sale` / partner credit fields).

---

## When should you run these?

| Situation | Recommended command |
|-----------|---------------------|
| Changed `security/*.xml` or user groups | `--test-tags=sale_approval,gm_credit_approval` |
| Changed RSM/AGM/audit buttons or states | `--test-tags=sale_approval` |
| Changed GM credit buttons or credit checks | `--test-tags=gm_credit_approval` |
| Release candidate / regression | `--test-tags=abm_test_suite` |
| Only stock/delivery changes | `--test-tags=sale_flow` |

---

## Manual spot-checks (optional, mirrors the tests)

After tests pass, you can sanity-check in the UI on a **staging** database:

1. Log in as **Create SO** user — create draft, confirm you **cannot** edit after RSM step.
2. Log in as **assigned RSM** — see only your region; approve draft → RSM approved.
3. Log in as **assigned AGM** — for a **credit** order over limit, request GM approval; confirm AGM approve is blocked until GM acts.
4. Log in as **Sales / GM** — approve or reject the waiting credit request.
5. Continue **Audit** and **Accounting clearance** as in your SOP.

---

## Quick reference — test tags

| Tag | Runs |
|-----|------|
| `sale_approval` | Multilevel approval security + workflow |
| `gm_credit_approval` | GM credit exception workflow |
| `sale_flow` | Delivery, invoice, returns (no approval) |
| `abm_test_suite` | All of the above in this module |

---

## More detail

- Full scenario list: [test-scenarios.md](test-scenarios.md) (sections I and J)
- Commands and log tips: [how-to-run-tests.md](how-to-run-tests.md)
- End-to-end sales (non-security): [sales-workflow-guide.md](sales-workflow-guide.md)
