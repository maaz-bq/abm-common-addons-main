# custom_cost_gap_tools

SVL vs physical gap wizard and SVL realign server actions (quant on-hand).

## Install / upgrade after split from custom_stock_valuation_report

1. **Update Apps List** (if needed).
2. **Install** `custom_cost_gap_tools` first.
3. **Upgrade** `custom_stock_valuation_report` (CSR vs BS only).

Or one CLI:

```bash
odoo-bin -c conf -d DB -i custom_cost_gap_tools -u custom_stock_valuation_report --stop-after-init
```

Requires `queue_job` in `server_wide_modules` and `[queue_job] channels` including `server_action:1`.

## Queued Inventory → Reporting menus (channel `server_action`)

| Menu | What it does |
| --- | --- |
| **Sync Other Cost (all products)** | Copy `product.other_cost` onto positive internal quants |
| **SVL Adjustment (all products)** | SVL layer when **qty or value** ≠ quant × `standard_price` |
| **Refresh SVL (all products)** | SVL qty realign (skips when qty already within min gap) |
| **SVL qty/value check (all products)** | Queued scan → opens a **SVL Check Run**; use **Open mismatched products** when `done` |
| **SVL Check Runs** | History of check runs |

Batch size: `ir.config_parameter` `custom_cost_gap_tools.svl_realign_batch_size` (default 100).

## Server actions doc

`/odoo/custom/13.0/vat-docs/server_actions/product_svl_realign_to_quant_on_hand.md`