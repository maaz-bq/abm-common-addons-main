# bq_flagship — Flagship shop management (Odoo 13)

Implements the [flagship shop SOP](/odoo/DOCs/flagship/flagship_shop_SOP.md) as a single addon in **abm-common-addons-wt9** (`/odoo/custom/13.0/abm-common-addons-wt9/bq_flagship`).

## Install

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  -c /odoo/confs/odoo-13_ael9.conf \
  -d gdl_oct_mismatch_nov11 \
  -i bq_flagship --stop-after-init --xmlrpc-port=8120
```

## Admin setup

1. Assign **Flagship: Admin** to HQ configurators.
2. Set company **Default Flagship Analytic Group** (e.g. Heron) on the company form.
3. **Configuration → Shops**: create each shop (code ≤ 5 chars), HQ source/return internal locations, assign users.
4. Assign **Flagship: User** or **Manager** to shop staff (no Inventory/Sales app groups).
5. HQ creates **Transfer to Flagship** pickings; shops validate incoming and create **Return to HQ**.

## Tests

```bash
/odoo/env_gdltest/bin/python /odoo/odoo-13.0/odoo-bin \
  -c /odoo/confs/odoo-13_ael9.conf \
  -d gdl_oct_mismatch_nov11 \
  --test-enable --stop-after-init --test-tags=+bq_flagship --log-level=test --xmlrpc-port=8120
```

See `DECISIONS.md` and `SUDO_LOG.md` for GDL-specific behaviour (`custom_stock` location names, analytic assignment, etc.).