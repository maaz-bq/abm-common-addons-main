# -*- coding: utf-8 -*-
from odoo.tests.common import tagged

from .common import SaleFlowCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_flow')
class TestSaleJournalEntries(SaleFlowCommon):
    """Stock valuation journal entries on delivery and return."""

    def test_delivery_creates_stock_journal_entry(self):
        product = self._create_product(standard_price=100.0)
        self._seed_internal_stock(product, 5.0, unit_cost=100.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 5.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 5.0})

        stock_moves = self._stock_journal_for_picking(picking)
        self.assertTrue(
            stock_moves,
            'Expected stock valuation journal (type=entry) on delivery picking',
        )
        total_debit = sum(stock_moves.mapped('line_ids.debit'))
        total_credit = sum(stock_moves.mapped('line_ids.credit'))
        self.assertAlmostEqual(total_debit, total_credit, places=2)
        self.assertGreater(total_debit, 0.0)

    def test_return_creates_stock_journal_entry(self):
        product = self._create_product(standard_price=100.0)
        self._seed_internal_stock(product, 5.0, unit_cost=100.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 5.0,
        }])
        self._confirm_so(so)
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 5.0})

        return_pick = self._return_picking(picking, {product: 2.0})
        self._validate_picking(return_pick, {product: 2.0})

        stock_moves = self._stock_journal_for_picking(return_pick)
        self.assertTrue(
            stock_moves,
            'Expected stock valuation journal on return picking',
        )

    def test_invoice_links_to_sale_line(self):
        product = self._create_product(standard_price=50.0)
        self._seed_internal_stock(product, 2.0)

        so = self._create_sale_order([{
            'product_id': product,
            'product_uom_qty': 2.0,
            'price_unit': 175.0,
        }])
        self._confirm_so(so)
        sol = so.order_line
        picking = self._outgoing_pickings(so)[0]
        self._validate_picking(picking, {product: 2.0})

        invoice = self._invoice_for_picking(picking)
        inv_line = invoice.invoice_line_ids.filtered(lambda l: l.product_id == product)
        self.assertIn(sol, inv_line.mapped('sale_line_ids'))
