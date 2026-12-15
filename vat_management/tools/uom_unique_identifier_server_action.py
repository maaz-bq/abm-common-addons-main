# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).
"""
One-off repair: assign integer ``unique_identifier`` on all ``uom.uom`` rows.

Odoo UI server action (Settings → Technical → Server Actions), model ``uom.uom``,
Execute Python Code — run once after bad values (e.g. ``Pcs1``) were imported:

.. code-block:: python

    # Assign 5-digit span VAT UNITIDs (10001+) on all units (active + inactive).
    env['uom.uom'].assign_integer_unique_identifiers()

Or, if the action is bound to selected records and you still want a full renumber:

.. code-block:: python

    env['uom.uom'].assign_integer_unique_identifiers()

The method preserves unique **5-digit span** identifiers in **10000–99999** (e.g.
``10001``, ``10002``). Non-numeric values, numerics outside that range, and duplicate
span codes are reassigned from the next free code at **10001** or above (above the
current max preserved span code).
"""
