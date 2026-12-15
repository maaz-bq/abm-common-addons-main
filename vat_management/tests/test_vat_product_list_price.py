# -*- coding: utf-8 -*-
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install', 'vat_management')
class TestVatProductListPriceFromSale(TransactionCase):

    def setUp(self):
        super(TestVatProductListPriceFromSale, self).setUp()
        self.company = self.env['res.company'].create({'name': 'VAT LP Test Co'})
        self.team = self.env['crm.team'].create({
            'name': 'VAT LP Sales',
            'company_id': self.company.id,
        })
        self.partner = self.env['res.partner'].create({
            'name': 'VAT LP Customer',
            'company_id': self.company.id,
        })
        self.partner.action_verify()
        self.fg_tag = self.env['product.tags'].search(
            [('vat_finished_goods', '=', True)], limit=1,
        )
        if not self.fg_tag:
            self.fg_tag = self.env['product.tags'].create({
                'name': 'VAT LP FG Tag',
                'vat_finished_goods': True,
            })
        tmpl = self.env['product.template'].with_context(
            default_company_id=self.company.id,
        ).create({
            'name': 'VAT LP Product',
            'type': 'product',
            'categ_id': self.env.ref('product.product_category_all').id,
            'list_price': 50.0,
            'company_id': self.company.id,
            'product_tags_ids': [(6, 0, self.fg_tag.ids)],
        })
        self.product = tmpl.product_variant_id

    def test_set_list_price_from_last_sale_order_line(self):
        order_old = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'company_id': self.company.id,
            'team_id': self.team.id,
            'date_order': '2026-01-01 10:00:00',
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 1,
                'price_unit': 111.0,
            })],
        })
        order_old.action_confirm()
        order_new = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'company_id': self.company.id,
            'team_id': self.team.id,
            'date_order': '2026-06-01 10:00:00',
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 1,
                'price_unit': 222.0,
            })],
        })
        order_new.action_confirm()
        self.product.product_tmpl_id.write({'list_price': 50.0})
        self.product.action_vat_set_list_price_from_last_sale()
        self.assertEqual(self.product.list_price, 222.0)

    def test_set_list_price_skips_non_finished_goods(self):
        plain_tmpl = self.env['product.template'].with_context(
            default_company_id=self.company.id,
        ).create({
            'name': 'Non-FG Product',
            'type': 'product',
            'categ_id': self.env.ref('product.product_category_all').id,
            'list_price': 50.0,
            'company_id': self.company.id,
        })
        plain = plain_tmpl.product_variant_id
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'company_id': self.company.id,
            'team_id': self.team.id,
            'order_line': [(0, 0, {
                'product_id': plain.id,
                'product_uom_qty': 1,
                'price_unit': 999.0,
            })],
        })
        order.action_confirm()
        plain.action_vat_set_list_price_from_last_sale()
        self.assertEqual(plain.list_price, 50.0)

    def test_set_list_price_on_approved_template_uses_sql_bypass(self):
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'company_id': self.company.id,
            'team_id': self.team.id,
            'date_order': '2026-06-01 10:00:00',
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 1,
                'price_unit': 222.0,
            })],
        })
        order.action_confirm()
        self.env.cr.execute(
            "UPDATE product_template SET state = 'approve' WHERE id = %s",
            (self.product.product_tmpl_id.id,),
        )
        self.product.product_tmpl_id.invalidate_cache(['state'])
        with self.assertRaises(Exception):
            self.product.write({'list_price': 1.0})
        self.product.action_vat_set_list_price_from_last_sale()
        self.assertEqual(self.product.list_price, 222.0)

    def test_vat_sale_unit_price_from_list_price(self):
        wizard = self.env['vat.data.send.wizard'].new({'target_model': 'sale'})
        product = self.env['product.product'].new({'list_price': 123.45})
        self.assertEqual(wizard._vat_sale_unit_price(product), 123.45)
