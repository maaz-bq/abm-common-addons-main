# -*- coding: utf-8 -*-
import uuid

from odoo.tests.common import TransactionCase


class FlagshipTestCommon(TransactionCase):

    def setUp(self):
        super(FlagshipTestCommon, self).setUp()
        suffix = uuid.uuid4().hex[:6]
        self.company = self.env.ref('base.main_company')
        self.group_user = self.env.ref('bq_flagship.group_flagship_user')
        self.group_manager = self.env.ref('bq_flagship.group_flagship_manager')
        self.group_admin = self.env.ref('bq_flagship.group_flagship_admin')

        self.analytic_group = self.env['account.analytic.group'].sudo().create({
            'name': 'Heron Test %s' % suffix,
            'company_id': self.company.id,
        })
        self.company.sudo().write({
            'flagship_default_analytic_group_id': self.analytic_group.id,
        })

        StockLocation = self.env['stock.location'].sudo()
        parent = self.env.ref('stock.stock_location_stock')
        self.hq_source = StockLocation.create({
            'name': 'HQ FS Source %s' % suffix,
            'usage': 'internal',
            'location_id': parent.id,
            'company_id': self.company.id,
        })
        self.hq_return = StockLocation.create({
            'name': 'HQ FS Return %s' % suffix,
            'usage': 'internal',
            'location_id': parent.id,
            'company_id': self.company.id,
        })

        Shop = self.env['flagship.shop'].sudo()
        self.shop_cumilla = Shop.create({
            'name': 'Cumilla Test %s' % suffix,
            'code': ('C' + suffix)[:5],
            'company_id': self.company.id,
            'source_location_id': self.hq_source.id,
            'return_location_id': self.hq_return.id,
            'analytic_group_id': self.analytic_group.id,
        })
        ban_code = ('B' + suffix)[:5]
        self.shop_banani = Shop.create({
            'name': 'Banani Test %s' % suffix,
            'code': ban_code,
            'company_id': self.company.id,
            'source_location_id': self.hq_source.id,
            'return_location_id': self.hq_return.id,
            'analytic_group_id': self.analytic_group.id,
        })

        self.user_cumilla = self._create_flagship_user(
            'cumilla_%s@test.com' % suffix, self.shop_cumilla,
        )
        self.user_banani = self._create_flagship_user(
            'banani_%s@test.com' % suffix, self.shop_banani,
        )
        self.user_both = self._create_flagship_user(
            'both_%s@test.com' % suffix, self.shop_cumilla | self.shop_banani,
        )
        self.user_none = self._create_flagship_user(
            'none_%s@test.com' % suffix, Shop.browse(),
        )

        self.product_storable = self.env['product.product'].sudo().search(
            [('type', '=', 'product')], limit=1,
        )
        self.assertTrue(self.product_storable, 'Need at least one storable product in DB for tests')
        self.partner_customer = self.env['res.partner'].sudo().search([
            ('customer_rank', '>', 0),
            ('state', '=', 'approved'),
        ], limit=1)
        if not self.partner_customer:
            self.partner_customer = self.env['res.partner'].sudo().search(
                [('customer_rank', '>', 0)], limit=1,
            )
        self._ensure_flagship_catalog(self.partner_customer, self.product_storable)

    def _ensure_flagship_catalog(self, partner, product):
        cr = self.env.cr
        if partner:
            cr.execute(
                'UPDATE res_partner SET is_flagship = %s WHERE id = %s',
                (True, partner.id),
            )
            partner.invalidate_cache(['is_flagship'], partner.ids)
        if product:
            cr.execute(
                'UPDATE product_template SET is_flagship = %s WHERE id = %s',
                (True, product.product_tmpl_id.id),
            )
            cr.execute(
                'UPDATE product_product SET is_flagship = %s WHERE product_tmpl_id = %s',
                (True, product.product_tmpl_id.id),
            )
            product.product_tmpl_id.invalidate_cache(['is_flagship'])
            product.invalidate_cache(['is_flagship'], product.ids)

    def _cash_journal_for_company(self, company):
        journal = self.env['account.journal'].sudo().search([
            ('type', 'in', ('cash', 'bank')),
            ('company_id', '=', company.id),
        ], limit=1)
        self.assertTrue(journal, 'Need a cash/bank journal for payment tests')
        return journal

    def _create_flagship_user(self, login, shops):
        user = self.env['res.users'].sudo().create({
            'name': login,
            'login': login,
            'email': login,
            'company_id': self.company.id,
            'company_ids': [(6, 0, self.company.ids)],
            'groups_id': [(6, 0, [self.group_user.id])],
        })
        if shops:
            shops.sudo().write({'user_ids': [(4, user.id)]})
        return user

    def _add_hq_stock(self, location, product, qty):
        self.env['stock.quant'].sudo()._update_available_quantity(product, location, qty)

    def _set_shop_stock(self, shop, product, qty):
        """Set on-hand qty without validating pickings (GDL stock valuation hooks)."""
        self.env['stock.quant'].sudo()._update_available_quantity(
            product, shop.location_id, qty,
        )

    def _create_transfer_picking_draft(self, shop, product, qty):
        return self.env['stock.picking'].sudo().create({
            'picking_type_id': shop.transfer_type_id.id,
            'location_id': shop.source_location_id.id,
            'location_dest_id': shop.location_id.id,
            'move_lines': [(0, 0, {
                'name': product.name,
                'product_id': product.id,
                'product_uom_qty': qty,
                'product_uom': product.uom_id.id,
                'location_id': shop.source_location_id.id,
                'location_dest_id': shop.location_id.id,
            })],
        })