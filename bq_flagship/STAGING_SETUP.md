# Flagship shops — staging / production setup

Use this checklist when deploying `bq_flagship` (and `stock_barcode_manual_serial`) to **staging or production**.  
Demo data is **not** part of the module (no demo XML). Use **`scripts/load_flagship_demo.sh`** only on dev DBs.

**Install command (typical):**

```bash
odoo-bin -c <conf> -d <db> -u bq_flagship,stock_barcode_manual_serial --stop-after-init
```

---

## 1. Access groups (users)

Assign via **Settings → Users & Companies → Users → (user) → Access Rights** (or **Other** tab groups):

| Group | Who |
|--------|-----|
| **Flagship: Admin** | HQ — creates shops, assigns users, company defaults |
| **Flagship: Manager** | Shop manager — pricelist write, same shop scope as user |
| **Flagship: User** | Shop staff — Flagship app only (sales, stock, barcode) |
| **Inventory / Stock User** | HQ warehouse — creates **Transfer to Flagship** pickings (not a flagship group) |

Shop users also need **Sales / Internal User** (`base.group_user`) — implied by Flagship User.

---

## 2. Company default (once)

**Settings → Companies → (your company) → Flagship tab**

- **Default analytic group** — branch group used when a new shop has no analytic group set (e.g. “Heron” / your branch dimension).

---

## 3. HQ stock locations (before first shop)

Create **two internal locations** under your main stock tree (not under a shop warehouse):

**Inventory → Configuration → Locations** (or GDL **Store Location** menu if you use `custom_stock`)

| Location | Usage | Purpose |
|----------|--------|---------|
| e.g. *HQ Flagship Dispatch* | Internal | **Source** for replenishment to shops (`source_location_id`) |
| e.g. *HQ Flagship Returns* | Internal | **Return** destination from shops (`return_location_id`) |

- Do **not** mark these as **Flagship store** (only shop warehouse locations get that flag).
- Ensure **category ↔ location account** settings exist for products you will transfer (`cat.loc.acc.settings` if required by GDL).

---

## 4. Create a flagship shop (warehouse + types)

**Flagship → Configuration → Shops** → **Create**

**Flagship: Admin** required.

| Field | Notes |
|--------|--------|
| **Name** | Display name (e.g. Heron Cumilla) |
| **Code** | Max **5** chars — becomes warehouse code (e.g. `HCUM`) |
| **Company** | Company |
| **HQ logistics → Source location** | HQ dispatch location (step 3) |
| **HQ logistics → Return location** | HQ return location (step 3) |
| **Analytic group** | Optional; else company default is used |
| **Sales defaults → Walk-in customer** | Default partner on new SOs (optional) |
| **Auto-validate delivery** | Off if shop should scan serials and validate manually |

**On save, the module automatically:**

- Creates a **warehouse** (`<code>` / Stock / …) and links **Flagship store** on all locations under that warehouse
- Creates **Delivery** operation type (`flagship_role = sale`, **manual serial** barcode on deliveries)
- Creates **Transfer to Flagship – &lt;shop&gt;** (`flagship_role = transfer`) and **Return to HQ – &lt;shop&gt;** (`flagship_role = return`)
- Creates shop **pricelist** and **analytic account**

**Verify:**

- **Inventory → Configuration → Warehouses** — new warehouse exists
- **Inventory → Configuration → Locations** — filter **Flagship stores** — all under `HCUM` (etc.) checked
- **Inventory → Configuration → Operation Types** — delivery type: **Serial/Lot Assignment = Manual** (if `stock_barcode_manual_serial` is installed)

---

## 5. Assign shop users

**Flagship → Configuration → Shops → (shop) → Users tab**

Add users with **Flagship: User** or **Flagship: Manager**.  
They only see that shop’s orders, pickings, quants, and pricelist (record rules).

Optional: **Settings → Users** → set **Flagship Shops** (admin-only field) for visibility.

---

## 6. Flagship products

**Inventory → Products → Products** (or Sales catalog)

Open product template → enable **Flagship product** (`is_flagship`) — **Flagship: Admin** only on the form.

- Only **storable** products (`type = product`) appear in **Flagship → Inventory → Products in branch** and on flagship sales.
- For **serial barcode** at delivery: set **Tracking = By unique serial number**.

---

## 7. Flagship customers

**Contacts** (admin) or **Flagship → Sales → Customers** (shop user list)

- Create / open partner → **Flagship customer** (`is_flagship`) — admin on standard contact form; shop users only see partners with `is_flagship = True`.
- Complete GDL approval (`zb_partner_approve`) as you do for other customers.
- Set as shop **Default partner** on the shop form for walk-in sales.

---

## 8. Pricelist

Created with the shop: **Flagship → Pricing → Pricelists** (shop manager can edit items).

Link lines per product or global fixed price as needed.

---

## 9. Stock into the shop

**HQ (Inventory user, not Flagship User):**

1. **Inventory → Operations → Transfers** (or Inventory overview)
2. Create internal transfer: **HQ source** → **&lt;CODE&gt; / Stock** (shop stock location)
3. Use operation type **Transfer to Flagship – &lt;shop&gt;**
4. Validate at HQ; shop validates **Flagship → Inventory → Incoming Transfers**

For **serial** products: stock must exist at shop location with **lots/serials** (normal receipt or inventory adjustment).

---

## 10. Sales and delivery barcode flow (shop user)

1. **Flagship → Sales → Orders** → Create → confirm (flagship approval bypass when catalog is flagship)
2. Open **delivery** (from SO or **Inventory** picking if visible to admin)
3. On delivery form → **Scan barcode** (tracked products, not done/cancel)
4. Scan **serial** labels (manual mode — no product barcode first)
5. **Validate** on scan page → readonly **done** view; or validate from delivery form

**Scan barcode** is hidden when delivery is **Done** / **Cancelled**.

---

## 11. Payment journal (optional)

**Flagship → Configuration → Shops** (admin):

- **Payment journal** — cash/bank for **Flagship → Sales → Receive payment**
- **Auto-create & post invoice on delivery** — only if you want invoices posted when delivery validates

---

## Navigation map (shop user)

```
Flagship
├── My Shop
├── Sales
│   ├── Orders
│   ├── Receive payment
│   └── Customers
├── Inventory
│   ├── Incoming Transfers
│   ├── Returns to HQ
│   ├── Products in branch
│   ├── Stock On Hand
│   └── Serials in stock
└── Pricing
    └── Pricelists
```

**Flagship: Admin** additionally:

```
Flagship → Configuration → Shops
Flagship → Reporting → Analytic by Branch
Settings → Companies → Flagship tab
```

---

## 11. Install / upgrade on large databases

If install fails with `CacheMiss` on `stock.move(…).picking_id` and then **`MemoryError`** during module load, the server is on a build that still had **`store=True`** on flagship related fields on `stock.move` / `stock.picking` / `product.product`. Deploy **≥ 13.0.1.0.36** and install or upgrade again. Rules do not depend on those stored columns.

---

## 12. Deploy checklist

- [ ] Code on server: `bq_flagship` **≥ 13.0.1.0.36**, `stock_barcode_manual_serial` current
- [ ] `-u bq_flagship,stock_barcode_manual_serial` on staging DB
- [ ] Create real shops, products (`is_flagship`), customers (`is_flagship`), HQ locations, users
- [ ] Test: SO → delivery → Scan barcode → validate

---

## Demo data (dev only)

See **`scripts/README.md`** and **[DEMO_SCENARIOS.md](DEMO_SCENARIOS.md)** — shell/scripts only, never on staging/production unless intentional.