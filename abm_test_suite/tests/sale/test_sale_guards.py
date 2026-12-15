# -*- coding: utf-8 -*-
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import tagged

from .common import SaleFlowCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_flow')
class TestSaleGuards(SaleFlowCommon):
    """Guard rails: partner approval, stock checks, picking cancel."""

    def test_unapproved_partner_cannot_confirm(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 5.0)

        so = self._create_sale_order(
            [{'product_id': product, 'product_uom_qty': 1.0}],
            partner=self.draft_customer,
        )
        with self.assertRaises(UserError):
            so.action_confirm()

    def test_insufficient_stock_confirm_blocked_when_warning_off(self):
        self._ensure_setting('hide_check_availability_warning', False)
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 2.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 10.0,
        }])
        with self.assertRaises(ValidationError):
            so.action_confirm()
        self._ensure_setting('hide_check_availability_warning', True)

    def test_cancel_picking_requires_note_and_clears_reserve(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 5.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 3.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]

        with self.assertRaises(UserError):
            picking.action_cancel()

        picking.write({'note': 'ABM test cancel'})
        picking.action_cancel()
        self.assertAlmostEqual(so.order_line.order_reserve_stock, 0.0)
