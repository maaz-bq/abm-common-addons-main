# Flagship dev scripts

Not loaded by Odoo install/upgrade. Run manually against a **dev** database.

## `load_flagship_demo.sh`

Loads full demo (HCUM/HBAN/HMIR, users, HQ stock, incoming transfer) plus 20 serial units at Cumilla:

```bash
chmod +x scripts/load_flagship_demo.sh
./scripts/load_flagship_demo.sh /odoo/confs/odoo-13_ael9.conf gdl_oct_mismatch_nov11
```

## Odoo shell snippets

```python
# Full scenario (idempotent if not already marked loaded)
env['flagship.shop'].load_demo_scenarios()

# Re-run anyway (clears loaded flag first)
env['ir.config_parameter'].sudo().set_param('bq_flagship.demo_scenarios_loaded', '0')
env['flagship.shop'].load_demo_scenarios()

# Serial barcode sample (needs HCUM from above)
env['flagship.shop'].ensure_cumilla_serial_barcode_demo()

# Open / refresh demo incoming transfer only
env['flagship.shop'].ensure_demo_incoming_transfer()

env.cr.commit()
```

See **DEMO_SCENARIOS.md** for logins and test flows.