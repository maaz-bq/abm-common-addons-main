# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).
"""
Server actions for ``product.product.v_fg_code`` (10-digit VAT finished-goods code).

Company → prefix (first two digits) uses ``res.company.short_code`` (from ``custom_stock``):
WBL → 37, AEL → 18, GDL → 23. Products use ``company_id`` when set, otherwise ``env.company``.

Create under Settings → Technical → Server Actions, model ``product.product``,
Action To Do: Execute Python Code.

**(1) Assign codes to selected variants (or all missing if nothing selected)**

.. code-block:: python

    Product = env['product.product']
    if records:
        Product.assign_v_fg_codes(records)
    else:
        Product.assign_v_fg_codes()

**(2) Optional — clear codes on selected variants (manual repair only)**

.. code-block:: python

    for product in records:
        product.v_fg_code = False
"""
