# Sudo usage log — bq_flagship

| Location | Why |
|----------|-----|
| `flagship.shop.create()` | Creates `stock.warehouse`, `product.pricelist`, `account.analytic.account`, and extra `stock.picking.type` records. Creator is Flagship Admin but sub-models belong to stock/analytic apps; uses `env['…'].sudo()` so shop setup succeeds in one transaction. |