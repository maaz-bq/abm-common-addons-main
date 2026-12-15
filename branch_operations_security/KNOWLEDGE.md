# Branch Operations Security — Knowledge Base

> Module: `branch_operations_security`
> Odoo: 13.0 · Path: `custom/13.0/abm-common-addons/branch_operations_security`
> Purpose: Scope a *Branch Officer* role to operate only on the sale orders and
> stock transfers that belong to their own branch (work location).

---

## 1. Why this module exists (motivation)

The business needs a **Branch Officer** role: a branch-level user who can do day‑to‑day
sales and inventory work **only for their own branch**, without seeing or touching
other branches' documents.

Concretely, a Branch Officer must be able to:

1. Create and edit **their own draft quotations**.
2. View / work with the **confirmed (done) sale orders that belong to their branch**.
3. **View, edit, create stock transfers** (any type) that touch their branch.
4. **Validate deliveries** for their branch's orders (which, as a side effect, writes
   back to the related sale order).

The tricky part is that Odoo's standard Sales and Inventory roles are *broad* — a
salesperson with "All Documents" can see every order in the company. So the real
problem isn't "grant access", it's **scoping access down** without breaking the
standard workflows that quietly depend on write access (delivery validation, invoice
creation, stored-field recomputes).

This module solves that with **one dedicated group + a small set of record rules +
the minimum model-level ACLs**, and deliberately keeps the Branch Officer **out of the
standard broad Sales groups**.

---

## 2. Key domain facts about this deployment

These environment-specific facts drove most of the design decisions:

| Fact | Where it comes from | Consequence |
|------|--------------------|-------------|
| `sale.order.shop_id` = the branch (a `stock.location`) | `custom_sale` (`shop_id` defaults to `user.work_location_id`) | "Same branch" is expressed as `shop_id == user.work_location_id`. |
| `res.users.work_location_id` = the user's branch | `custom_common_settings` | This is the anchor for every branch comparison. |
| Orders are confirmed **directly into `state = 'done'`** | `custom_sale` `self.write({'state': 'done', ...})` | The "live/working" confirmed state here is `done`, **not** the standard `sale`. |
| Delivery validation writes back to the sale order | `custom_stock` `button_validate → create_invoice` | Branch Officers need **write** on done branch orders, not just read. |
| The sale order form pulls in `service.schedule` & friends | `service_ogroni_gdl` | Branch Officers need read ACLs on those models too. |

---

## 3. The mental model: ACLs vs Record Rules

This is the single most important concept for understanding (and maintaining) this module.

```mermaid
flowchart TD
    A[User performs an operation<br/>read / write / create / unlink] --> B{ir.model.access<br/>ACL check}
    B -- "no ACL grants this op<br/>on this MODEL TYPE" --> X[AccessError:<br/>'not allowed to access<br/>documents of type X']
    B -- "at least one ACL grants it" --> C{ir.rule<br/>Record Rule check}
    C -- "record does NOT match<br/>the allowed domain" --> Y[AccessError:<br/>'operation was rejected<br/>because of the following rules']
    C -- "record matches" --> Z[Operation allowed]
```

- **`ir.model.access` (ACL)** answers: *"Can this group touch this **model type** at all?"*
  (e.g. may a Branch Officer read `account.tax`?). Errors look like:
  *"not allowed to access documents of type 'X'"*.
- **`ir.rule` (Record Rule)** answers: *"Among records of that type, **which specific
  rows**?"* (e.g. only orders where `shop_id == my branch`). Errors look like:
  *"operation … was rejected because of the following rules"*.
- **Views never restrict records.** `groups_id` + `attrs` on a view only change which
  *fields* are visible/editable once a record is open. They cannot hide a row from a
  list. Record-level visibility is **only** ACL + record rules.

### How record rules combine (the rule that bit us twice)

```mermaid
flowchart LR
    subgraph "Effective domain for (model, operation)"
      direction TB
      G["AND of all GLOBAL rules<br/>(global=True, e.g. multi-company)"]
      O["OR of all GROUP rules<br/>that belong to the user's groups<br/>AND are flagged for this operation"]
      G --- AND((AND)) --- O
    end
```

Critical consequences:

1. **Group rules are OR'd** → a record rule can only *widen* access, never *narrow* it.
   If the user is in **another** group that has a permissive rule (e.g. Sales "All
   Documents" → `[(1,'=',1)]`), that OR wins and they see everything. **Fix:** keep the
   Branch Officer out of broad groups.
2. **A group with *no* rule does not grant bypass.** Only rules that actually exist for
   the user's groups are OR'd. So implying `stock.group_stock_user` (which has *no*
   group rule on `stock.picking`) and adding our own restrictive picking rule **does**
   restrict — because stock only ships *global* picking rules, no group "see‑all" rule.
3. **Per-operation flags matter.** A rule with `perm_write=0` simply doesn't participate
   in write decisions; it neither grants nor blocks writes. This lets us give different
   scopes for read vs write.

---

## 4. What the module ships

```
branch_operations_security/
├── __manifest__.py
├── __init__.py
└── security/
    ├── branch_operations_groups.xml   # the group + module category
    ├── ir.model.access.csv            # model-level ACLs
    └── branch_operations_rules.xml    # record rules (the scoping)
```

### 4.1 The group

`group_branch_officer` implies:

- `base.group_user` — internal user baseline.
- `stock.group_stock_user` — Inventory app + all stock model ACLs/menus.

It is **deliberately NOT** a member of `sales_team.group_sale_salesman` /
`group_sale_salesman_all_leads` / `sales_security.group_create_so`, because those carry
permissive `sale.order` rules that would OR-widen visibility back to "all orders".

### 4.2 Model-level ACLs (`ir.model.access.csv`)

Because the Branch Officer is **not** a standard salesperson, they don't inherit the
salesperson's ACLs. We therefore re-grant the minimum the sale-order form needs:

| Group of models | Perms | Why |
|---|---|---|
| `sale.order`, `sale.order.line` | R/W/C (+unlink on line) | The core documents. |
| `res.partner`, `product.template`, `product.product`, `uom.uom` | read | Referenced on the order. |
| `product.attribute(.value)`, `product.template.attribute.value`, `product.pricelist`, `product.supplierinfo` | read | Product configuration & pricing. |
| `product.attribute.custom.value` | R/W/C/U | Written when configuring variant lines on a quotation. Defined in the **`sale`** module → xmlid `sale.model_product_attribute_custom_value`. |
| `account.tax`, `account.tax.group`, `account.journal`, `account.account`, `account.payment.term`, `account.analytic.account`, `account.analytic.tag` | read | Tax/pricing/accounting fields on the order. |
| `ir.property` | read | Product price/property lookups. |
| `service.schedule`, `service.schedule.line`, `service.schedule.product.line`, `gdl.zone`, `parts.label`, `hr.employee` | read | Pulled into the SO form by `service_ogroni_gdl`. |

Stock ACLs are **not** listed here — they come for free via `stock.group_stock_user`.

### 4.3 Record rules (`branch_operations_rules.xml`)

| Rule | Model | Domain | R | W | C | U |
|---|---|---|:-:|:-:|:-:|:-:|
| own draft quotations | `sale.order` | `state=draft AND create_uid=user` | ✔ | ✔ | ✔ | ✗ |
| done orders at branch | `sale.order` | `state=done AND shop_id=work_location` | ✔ | ✔ | ✗ | ✗ |
| own draft lines | `sale.order.line` | `order.state=draft AND order.create_uid=user` | ✔ | ✔ | ✔ | ✔ |
| done lines at branch | `sale.order.line` | `order.state=done AND order.shop_id=work_location` | ✔ | ✔ | ✗ | ✗ |
| transfers at branch | `stock.picking` | `location_id=work_location OR location_dest_id=work_location` | ✔ | ✔ | ✔ | ✗ |

> `✗` = intentionally disabled.

**Effective `sale.order` access** (OR of the two sale-order rules):

- **Read / Write:** own drafts **OR** done orders at my branch.
- **Create:** own drafts only.
- **Delete:** never.

---

## 5. Workflows

### 5.1 Opening a sale order (the ACL cascade we resolved)

```mermaid
sequenceDiagram
    participant U as Branch Officer
    participant SO as sale.order form
    participant ACL as ir.model.access
    participant RR as ir.rule

    U->>SO: open order
    SO->>RR: read sale.order row
    RR-->>SO: row matches (own draft / done@branch) ✔
    SO->>ACL: read related types<br/>(service.schedule, product.*, account.*, ...)
    Note over ACL: If any type lacks an ACL →<br/>"not allowed to access type X"
    ACL-->>SO: all required types granted ✔
    SO-->>U: form renders
```

The earlier `service.schedule`, then `product.attribute.custom.value` errors were each
a **missing ACL** for a related model type — not a record-rule problem. We added the
read ACLs (mirroring what the standard salesperson and the RSM/AGM approver module
already grant) to clear the cascade.

### 5.2 Validating a delivery (why done orders must be writable)

```mermaid
sequenceDiagram
    participant U as Branch Officer
    participant P as stock.picking
    participant Core as sale_stock (core)
    participant CS as custom_stock
    participant O as sale.order (done)

    U->>P: button_validate()
    P->>Core: super().button_validate()
    Core->>O: recompute stored fields<br/>(qty_delivered, invoice_status, ...)  [WRITE]
    Note over O: needs WRITE on the done order
    P->>CS: create_invoice()
    CS->>O: invoice_ids / invoice_status /<br/>invoice_count / is_service_invoice  [WRITE]
    CS->>O: order_line.order_reserve_stock  [WRITE]
    O-->>U: delivery validated ✔
```

Because `custom_sale` confirms orders into **`done`**, the orders being delivered are
`done`. The validation writes back to them in the **user's** context (not sudo), and the
*core* stored-field recompute does too — so a read-only rule is not enough. Hence the
"done orders at branch" rule grants **write**. (Sudo-ing only the custom writes would
not have helped, because the core recompute write would still be blocked.)

> The `sale` (non-done) state was explicitly removed from these rules: in this
> deployment confirmed orders live in `done`, so plain `sale` access was unnecessary.

### 5.3 Stock transfers

```mermaid
flowchart TD
    P["stock.picking row"] --> Q{location_id == work_location<br/>OR<br/>location_dest_id == work_location?}
    Q -- yes --> Allow["Branch Officer may read / write / create"]
    Q -- no --> Deny["Not visible to Branch Officer"]
```

- The Branch Officer gets the full Inventory app via `stock.group_stock_user`, but the
  picking rule filters every operation-type list down to transfers touching their branch.
- **Create constraint:** with `perm_create` + this domain, they can only create a
  transfer whose source *or* destination is their branch — they cannot move stock
  between two *other* branches.
- All picking types are covered (internal transfers, outgoing deliveries, incoming
  receipts), which is what keeps delivery validation working.

---

## 6. Design decisions & rationale

| # | Decision | Why | Alternative rejected |
|---|----------|-----|----------------------|
| 1 | A **dedicated group**, not reuse of a Sales group | Standard Sales groups carry permissive `[(1,'=',1)]` / personal rules that OR-widen access | Adding rules to `group_sale_salesman` — would affect all salespeople. |
| 2 | Keep Branch Officer **out** of broad Sales groups | OR-combination means any broad group re-leaks all orders | Try to "subtract" with a stricter rule — impossible; rules only widen. |
| 3 | "Same branch" = `shop_id == work_location_id` | These are the existing custom fields representing branch on the order and the user | A new branch field — unnecessary duplication. |
| 4 | **Read+write** on `done` branch orders | Delivery validation + core recompute write back to the order in user context | Read-only rule — breaks `button_validate`. Sudo the writes — core recompute still blocked. |
| 5 | Re-grant **read ACLs** for the SO form's related models | Branch Officer isn't a salesperson, so doesn't inherit those ACLs; the form reads them | Leave them out — endless "type X not allowed" errors. |
| 6 | **Imply `stock.group_stock_user`** + one restrictive picking rule | Stock has only *global* picking rules (no group see‑all), so our rule genuinely restricts; avoids hand-maintaining ~15 stock ACLs | Hand-copy every stock ACL — more rows, more drift. |
| 7 | `perm_unlink = 0` almost everywhere | Branch Officers operate, they don't delete master documents | Allow delete — data-loss risk. |
| 8 | Scoping via **record rules**, not views | Views can't hide rows; only ACL + rules control record visibility | View-only "security" — not real security. |

---

## 7. Trade-offs & things to watch

- **`done` orders are writable at the record level.** If you want them to *look*
  read-only in the UI (block manual field edits while still allowing the delivery/invoice
  cascade), add **view-level `readonly` attrs** scoped to `group_branch_officer`. Do
  **not** tighten the record rule, or validation breaks again.
- **`stock.move` / `stock.move.line` are not separately scoped.** They keep the default
  company-only global rule, so opening an allowed picking works. If you want the
  Operations/Moves list views to also hide other branches' lines, add matching
  location-based rules on those two models.
- **`shop_id` must be set correctly** on orders, and **`work_location_id`** on users —
  both rules and the done-order visibility hinge on them.
- **Auto-lock interaction:** if the "Lock Confirmed Sales" setting is on and a flow
  transitions an order's state during a write, ensure the target state is still covered
  by a write-enabled rule.

---

## 8. Install / upgrade

```bash
# from the Odoo root
./odoo-bin -c odoo13_ael.conf -u branch_operations_security --stop-after-init
```

Then: **Settings → Users** → assign the user the **Branch Officer** group, ensure their
**Work Location** (`work_location_id`) is set, and remove any broad Sales group
(*User: All Documents* / *Own Documents Only* / *Create SO*) so nothing OR-widens the
scope.

---

## 9. Quick troubleshooting

| Symptom | Most likely cause | Fix |
|---|---|---|
| User still sees other branches' orders | User is in a broad Sales group (OR-widens) | Remove `group_sale_salesman[_all_leads]`, `group_create_so`. |
| "not allowed to access documents of type **X**" | Missing **ACL** for related model `X` | Add a read row for `X` in `ir.model.access.csv` (mind the module that *defines* `X`). |
| "operation … rejected because of the following rules" | **Record rule** domain doesn't match the row | Check the row's `state` / `shop_id` / location vs the rule. |
| Delivery validate rejected on `sale.order` write | Done-order write rule not matching (`shop_id` mismatch or state ≠ done) | Verify `order.shop_id == user.work_location_id`. |
| `No matching record found for external id 'a.model_b'` on upgrade | Model `b` is defined in a different module than assumed | Use the correct xmlid prefix (e.g. `product.attribute.custom.value` lives in `sale`). |
```
