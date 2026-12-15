# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests.common import SavepointCase


class TestSnRetrofit(SavepointCase):
    @classmethod
    def _drop_ghost_not_null_constraints(cls):
        """Neutralise legacy NOT NULL columns whose Python field is no longer
        on the active addons path.

        This DB carries DDL remnants (e.g. ``res_partner.mobile_customer_type``,
        ``product_template.sale_line_warn``) from modules that have been
        partially removed: the column is still NOT NULL with no default, but
        the ORM no longer knows about the field, so plain ``.create()`` omits
        it and PG rejects the INSERT. ``SavepointCase`` wraps the whole test
        class in a PostgreSQL savepoint, and Postgres DDL is transactional, so
        every constraint we drop here is rolled back on tear-down and
        production data is untouched.
        """
        tables_models = [
            ("res_partner", "res.partner"),
            ("product_template", "product.template"),
            ("product_product", "product.product"),
            ("stock_quant", "stock.quant"),
            ("stock_production_lot", "stock.production.lot"),
            ("stock_inventory", "stock.inventory"),
            ("stock_inventory_line", "stock.inventory.line"),
        ]
        cr = cls.env.cr
        dropped = []
        for table, model_name in tables_models:
            if model_name not in cls.env.registry:
                continue
            known_fields = set(cls.env[model_name]._fields.keys())
            cr.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = %s
                  AND is_nullable = 'NO'
                  AND column_default IS NULL
                """,
                (table,),
            )
            for (col,) in cr.fetchall():
                if col == "id" or col in known_fields:
                    continue
                cr.execute(
                    'ALTER TABLE "%s" ALTER COLUMN "%s" DROP NOT NULL'
                    % (table, col)
                )
                dropped.append("%s.%s" % (table, col))
        return dropped

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Product = cls.env["product.product"]
        cls.Quant = cls.env["stock.quant"]
        cls.Lot = cls.env["stock.production.lot"]
        cls.Wizard = cls.env["stock.sn.retrofit.wizard"]

        cls._drop_ghost_not_null_constraints()

        cls.stock_location = cls.env.ref("stock.stock_location_stock")

        # Use an existing partner instead of creating a new one. This DB has a
        # legacy NOT NULL column (mobile_customer_type) on res_partner left
        # over from a module whose Python field declaration is no longer on
        # the active addons path, so plain res.partner.create() raises
        # NotNullViolation. Re-using an existing partner is portable across
        # any Odoo 13 DB.
        cls.partner = (
            cls.env.ref("base.partner_admin", raise_if_not_found=False)
            or cls.env.user.partner_id
        )

        cls.product = cls.Product.create({
            "name": "SN Retrofit Test Product",
            "type": "product",
            "tracking": "none",
        })
        cls.env["stock.quant"].with_context(inventory_mode=True).create({
            "product_id": cls.product.id,
            "location_id": cls.stock_location.id,
            "owner_id": cls.partner.id,
            "inventory_quantity": 5.0,
        })
        cls.product.tracking = "serial"

    def _make_wizard(self, **overrides):
        vals = {
            "product_id": self.product.id,
            "location_id": self.stock_location.id,
            "generation_method": "first_sn",
            "first_serial_number": "TEST-SN-0001",
            "count_to_assign": 5,
        }
        vals.update(overrides)
        return self.Wizard.create(vals)

    def _untracked_qty(self):
        quants = self.Quant.search([
            ("product_id", "=", self.product.id),
            ("lot_id", "=", False),
            ("location_id", "child_of", self.stock_location.id),
            ("quantity", ">", 0),
        ])
        return sum(quants.mapped("quantity"))

    # Case A - single location, first_sn method
    def test_a_first_sn_happy_path(self):
        wiz = self._make_wizard()
        self.assertEqual(wiz.untracked_qty, 5.0)
        wiz.action_retrofit()
        # 5 SN-tracked quants, each qty=1, all with owner preserved
        sn_quants = self.Quant.search([
            ("product_id", "=", self.product.id),
            ("lot_id", "!=", False),
            ("quantity", ">", 0),
        ])
        self.assertEqual(len(sn_quants), 5)
        self.assertTrue(all(q.quantity == 1.0 for q in sn_quants))
        self.assertTrue(all(q.owner_id == self.partner for q in sn_quants))
        # no untracked stock left
        self.assertEqual(self._untracked_qty(), 0.0)
        # serial names are TEST-SN-0001 .. 0005
        names = sorted(sn_quants.mapped("lot_id.name"))
        self.assertEqual(names, [
            "TEST-SN-0001", "TEST-SN-0002", "TEST-SN-0003",
            "TEST-SN-0004", "TEST-SN-0005",
        ])

    # Case C - duplicate SN already exists
    def test_c_duplicate_sn_raises(self):
        self.Lot.create({
            "product_id": self.product.id,
            "name": "TEST-SN-0003",
            "company_id": self.env.company.id,
        })
        wiz = self._make_wizard()
        with self.assertRaises(UserError):
            wiz.action_retrofit()

    # Case D - reserved untracked stock blocks the retrofit
    def test_d_reserved_quants_raise(self):
        quant = self.Quant.search([
            ("product_id", "=", self.product.id),
            ("lot_id", "=", False),
            ("quantity", ">", 0),
        ], limit=1)
        quant.sudo().write({"reserved_quantity": 2.0})
        wiz = self._make_wizard()
        with self.assertRaises(UserError):
            wiz.action_retrofit()

    # Case E - no stock.move / stock.valuation.layer generated
    def test_e_no_moves_or_svls_generated(self):
        Move = self.env["stock.move"]
        moves_before = Move.search_count([("product_id", "=", self.product.id)])
        SVL = self.env.get("stock.valuation.layer")
        svls_before = SVL.search_count([("product_id", "=", self.product.id)]) if SVL is not None else 0

        self._make_wizard().action_retrofit()

        moves_after = Move.search_count([("product_id", "=", self.product.id)])
        svls_after = SVL.search_count([("product_id", "=", self.product.id)]) if SVL is not None else 0
        self.assertEqual(
            moves_after, moves_before,
            "Retrofit must not create any stock.move (metadata-only change)",
        )
        self.assertEqual(
            svls_after, svls_before,
            "Retrofit must not create any stock.valuation.layer",
        )

    # Case F - in_date is preserved on each new SN-tracked quant
    def test_f_in_date_preserved(self):
        src = self.Quant.search([
            ("product_id", "=", self.product.id),
            ("lot_id", "=", False),
            ("quantity", ">", 0),
        ], limit=1)
        original_in_date = src.in_date
        self.assertTrue(original_in_date)

        self._make_wizard().action_retrofit()

        sn_quants = self.Quant.search([
            ("product_id", "=", self.product.id),
            ("lot_id", "!=", False),
            ("quantity", ">", 0),
        ])
        self.assertEqual(len(sn_quants), 5)
        self.assertTrue(
            all(q.in_date == original_in_date for q in sn_quants),
            "in_date must be preserved on retrofitted SN quants",
        )

    # Case G - every field that can be identical IS identical on each SN quant
    def test_g_all_copiable_fields_preserved(self):
        src = self.Quant.search([
            ("product_id", "=", self.product.id),
            ("lot_id", "=", False),
            ("quantity", ">", 0),
        ], limit=1)

        # Set other_cost_rate on the source if the custom field exists, so we
        # can verify it propagates (and that total_cost_rate / net_value are
        # per-unit identical afterwards).
        has_ocr = "other_cost_rate" in self.Quant._fields
        if has_ocr:
            src.sudo().write({"other_cost_rate": 7.5})

        # snapshot the source fields we expect to be preserved
        snapshot = {
            "location_id": src.location_id.id,
            "owner_id": src.owner_id.id,
            "package_id": src.package_id.id,
            "in_date": src.in_date,
        }
        if has_ocr:
            snapshot["other_cost_rate"] = src.other_cost_rate

        self._make_wizard().action_retrofit()

        sn_quants = self.Quant.search([
            ("product_id", "=", self.product.id),
            ("lot_id", "!=", False),
            ("quantity", ">", 0),
        ])
        self.assertEqual(len(sn_quants), 5)

        for q in sn_quants:
            self.assertEqual(q.location_id.id, snapshot["location_id"])
            self.assertEqual(q.owner_id.id, snapshot["owner_id"])
            self.assertEqual(q.package_id.id, snapshot["package_id"])
            self.assertEqual(q.in_date, snapshot["in_date"])
            self.assertEqual(q.quantity, 1.0)
            self.assertEqual(q.reserved_quantity, 0.0)
            # Related fields auto-derive from product / product template
            self.assertEqual(q.product_id, self.product)
            self.assertEqual(q.tracking, "serial")
            if has_ocr:
                self.assertEqual(q.other_cost_rate, snapshot["other_cost_rate"])
                # computed, depends on quantity * other_cost_rate
                self.assertEqual(q.total_cost_rate, 1.0 * snapshot["other_cost_rate"])
