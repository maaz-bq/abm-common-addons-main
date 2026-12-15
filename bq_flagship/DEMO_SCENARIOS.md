# Flagship demo — dev scripts & test scenarios

**Staging / production:** The module ships **no demo XML**. `-u bq_flagship` never loads demo users, shops, or menus.

**Development:** Run loaders from shell or **`scripts/load_flagship_demo.sh`** (see **`scripts/README.md`**).

**Default password for all demo users:** `FlagshipDemo2026!`

### Quick load

```bash
./bq_flagship/scripts/load_flagship_demo.sh /odoo/confs/odoo-13_ael9.conf YOUR_DEV_DB
```

Or shell:

```python
env['flagship.shop'].load_demo_scenarios()
env['flagship.shop'].ensure_cumilla_serial_barcode_demo()
env.cr.commit()
```

To force a full reload:

```python
env['ir.config_parameter'].sudo().set_param('bq_flagship.demo_scenarios_loaded', '0')
env['flagship.shop'].load_demo_scenarios()
```

---

## Demo assets (after load)

| Item | Value |
|------|--------|
| Product | First **Flagship Demo FG** in DB if present; otherwise first saleable storable product (id in `bq_flagship.demo_product_id`) |
| Serial barcode demo | **Flagship Demo Serial Phone** (`FLAGSHIP-DEMO-SERIAL`), lots `DEMO-SN-CUM-001` … `020` at **HCUM** via `ensure_cumilla_serial_barcode_demo()` |
| Customer | **Flagship Demo Walk-in Customer** (approved) |
| HQ source location | Flagship Demo HQ Source (500 on hand) |
| HQ return location | Flagship Demo HQ Return |
| Analytic group | Heron (company default) |
| Shops | Heron Cumilla (`HCUM`), Banani (`HBAN`), Mirpur (`HMIR`) |

Pre-loaded stock (approx.): Cumilla 25, Banani 15, Mirpur 0.  
One **HQ → Cumilla** incoming transfer (**10** pcs) is **confirmed, not validated**. Origin = `FLAGSHIP-DEMO-INCOMING`.

Refresh incoming only: `env['flagship.shop'].ensure_demo_incoming_transfer()`

---

## Users and what to test

### `flagship_demo_admin` — Flagship Admin (HQ)

- **Flagship → Configuration → Shops** (all three).
- Can create/edit shops, assign users, **Analytic by Branch**.

### `flagship_demo_hq` — HQ stock (replenishment)

- Normal **Inventory** (stock user) — transfers to shops.

### `flagship_demo_cumilla` — Flagship User (Cumilla only)

1. Only **Flagship** app.
2. **Incoming Transfers** → validate `FLAGSHIP-DEMO-INCOMING`.
3. **Stock On Hand** / serial demo product at Cumilla.
4. **Sales → Orders** → confirm SO → delivery → **Scan barcode**.
5. Cannot see other shops’ data.

### `flagship_demo_cumilla_mgr` — Manager (Cumilla)

- Same as user + **Pricing → Pricelists**.

### `flagship_demo_banani` / `flagship_demo_multi` / `flagship_demo_noshop`

- Shop isolation and negative tests (see previous walkthrough).

---

## Suggested walkthrough (30 min)

| Step | Login | Action |
|------|--------|--------|
| 1 | `flagship_demo_cumilla` | Validate incoming transfer |
| 2 | Same | SO + serial delivery scan |
| 3 | `flagship_demo_banani` | No Cumilla SO visible |
| 4 | `flagship_demo_cumilla_mgr` | Edit Cumilla pricelist |
| 5 | `flagship_demo_admin` | Review shops / flagship store locations |

Real deployment: **[STAGING_SETUP.md](STAGING_SETUP.md)**.