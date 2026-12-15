# -*- coding: utf-8 -*-
from odoo.addons.sale_approval_agm.tests.common import SaleApprovalCommon


class FastrackCashSaleCommon(SaleApprovalCommon):
    """Shared fixtures for cash fast-track sale tests."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_fast_track = cls._make_user(
            'fasttrack',
            [
                'base.group_user',
                'sales_security.group_create_so',
                'fastrack_cash_sale.group_cash_fast_track',
            ],
        )
        cls.credit_partner = cls._create_test_partner(
            name='Credit Fast Track Customer %s' % cls.suffix,
            sale_cluster_id=cls.cluster.id,
            sale_division_id=cls.division.id,
            sale_region_id=cls.region.id,
            payment_method='credit',
            credit_amount=100,
            credit_days=30,
            mobile='01700000000',
        )
        cls._ensure_hide_stock_warning()

    @classmethod
    def _ensure_hide_stock_warning(cls):
        Settings = cls.env['custom.common.settings'].sudo()
        setting = Settings.search([
            ('key', '=', 'hide_check_availability_warning'),
        ], limit=1)
        if setting:
            setting.write({'value': True})
            return
        max_code = Settings.search([], order='code desc', limit=1).code or 0
        Settings.create({
            'key': 'hide_check_availability_warning',
            'value': True,
            'code': max_code + 1,
        })

    def _create_cash_fast_track_order(self, partner=None, **extra_vals):
        partner = partner or self.credit_partner
        vals = {
            'partner_id': partner.id,
            'sale_payment_method': 'cash',
            'credit_amount': partner.credit_amount,
            'credit_days': partner.credit_days,
            'credit_diff': partner.credit_amount - partner.due_amount,
        }
        vals.update(extra_vals)
        order = self._create_sale_order(**vals)
        self._add_order_line(order, price_unit=50.0)
        return order
