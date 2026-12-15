# bq_flagship — implementation decisions

## Module naming & path

- SOP target module `flagship_shop` is implemented as **`bq_flagship`** (per owner request).
- Addon path: `abm-common-addons-wt9/bq_flagship` (shared wt9 repo, not gdl-custom).
- XML ids use prefix `bq_flagship.`; model technical names follow SOP (`flagship.shop`, etc.).

## Reference repos (local)

Paths under `/odoo/repo_read/flagship/` were used for record-rule and pricelist-access patterns (OCA operating_unit, sygel product_pricelist_access). Odoo 13 core under `/odoo/odoo-13.0/addons/` verified for warehouse/picking type APIs.

## Defaults applied (SOP §15)

- Invoicing is optional per shop: `flagship.shop.auto_create_invoice` (Flagship Admin only). When off, sale deliveries skip GDL auto-invoice; when on, delivery validate creates and **posts** the customer invoice via sudo (independent of global `auto_invoice_post` setting).
- HQ creates transfer pickings; flagship users validate incoming transfers and create returns.
- Partner visibility unrestricted until phase 8.
- `auto_validate_delivery` default True on new shops.

## Extra read ACLs (for sale/stock flows without standard app groups)

Added read (and `procurement.group` create/write) for: `procurement.group`, `stock.rule`, `stock.route`, `account.tax`, `account.payment.term`, `crm.team`, `product.category`, `uom.uom`, `res.currency`, `stock.location.route`.

## `stock.production.lot`

Lot serial numbers are globally readable for flagship users (read ACL only, no location rule) — shops need lot names on delivery lines when tracking is enabled.

## `stock.location` read (flagship user)

`rule_stock_location_fs` restricts reads to the shop warehouse tree **plus** `usage` in `customer`/`supplier`/`view`. Sale deliveries use **Customers** as `location_dest_id`; manual-serial barcode reconciliation also reads partner **view** roots (putaway). All of these are outside the shop tree.

## Roles: Admin vs shop operators

| Group | Scope |
|-------|--------|
| **Flagship: User** / **Manager** | Shop-scoped `ir.rule` (locations, warehouses, pickings, SO, pricelists, flagship customers, payment journals, BoM hidden, …). Manager adds pricelist write rules. |
| **Flagship: Admin** | **Does not imply User/Manager.** Uses normal Odoo HQ groups: Stock Manager, Sale Manager, Accounting Manager, MRP Manager, Analytic. **Not** subject to shop `ir.rule` domains. |

Assign HQ staff **only** `Flagship: Admin` (do not also add User/Manager on the same login, or shop rules OR back in).

Upgrade runs `sync_flagship_admin_group_implied()` to drop Manager/User from admin implied groups on existing DBs.

## Stored related fields (install safety)

`stock.move`, `stock.picking`, `product.product` flagship related fields are **not** `store=True`. Storing them triggers a full-table recompute on first install and can `MemoryError` on large staging/production databases (e.g. millions of `stock.move` rows). Record rules use `picking_type_id` / locations / `product_tmpl_id.is_flagship`, not stored move columns.

## Demo data (dev only)

- **No demo in the addon:** no manifest `demo` XML, no Configuration menus. Loaders live in `models/flagship_demo_loader.py`; run via **`scripts/load_flagship_demo.sh`** or Odoo shell (`load_demo_scenarios`, `ensure_cumilla_serial_barcode_demo`, …).
- **`remove_production_demo_artifacts`** on upgrade removes legacy demo menus/params from older versions.

## Delivery barcode (serials)

Flagship users are not full Inventory users but must scan serials on sale deliveries:

- **Groups:** `stock.group_production_lot` and `stock.group_tracking_lot` implied on `group_flagship_user` (without `group_stock_user`). Core `stock_barcode` skips `_step_lot` when `group_production_lot` is missing.
- **Operation type:** `flagship_role=sale` delivery types use `serial_assignment_mode=manual` (`stock_barcode_manual_serial`) so operators scan serial labels directly (no product barcode first).
- **JS:** Delivery form + fullscreen barcode client both listen on `barcode_scanned`; guard missing `target` in `stock_barcode_manual_serial` `barcode_form_view_guard.js` to avoid Odoo client error dialogs after a successful scan.

## Flagship approval bypass (sale + payment)

Mirrors **`fastrack_cash_sale`**: audit fields + direct confirm/post for flagship-only catalog (`flagship_shop_id`, `is_flagship` customer/products). Zone pipeline (RSM → Manager → Audit) and GDL **collection payment approval** stay unchanged for normal sales/payments. Sales: **Confirm order** sets `sale_payment_method=cash` and `flagship_approval_bypassed` (and `approval_bypassed` when `fastrack_cash_sale` is installed). Payments: `is_flagship_payment` / `cpa_skip_approval` + sudo journal posting (no Billing group).

## `stock.location.flagship_store`

Replaces the earlier computed `is_flagship` / `flagship_shop_id` on locations. Flagship shops set `flagship_store=True` on all locations under the shop warehouse view root at creation; HQ locations stay `False`. Filter flagship stores with `[('flagship_store', '=', True)]`.

## GDL `custom_stock` unique location name

`custom_stock` enforces unique `stock.location.name` per company. Standard warehouse creation reuses names like "Stock". Flagship shop creation passes context `flagship_warehouse_names=True` so sub-location names are prefixed with the warehouse code (`HCUM / Stock`, …).

## Menus visible to flagship users (besides Flagship app)

Typically: Discuss, Apps shortcut if any, and user menu — standard Inventory/Sales/Accounting roots stay hidden because flagship groups do not imply those app groups.