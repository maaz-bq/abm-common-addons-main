# -*- coding: utf-8 -*-
from odoo.addons.sale_approval_agm.tests.common import SaleApprovalCommon


class GmCreditApprovalCommon(SaleApprovalCommon):
    """Fixtures for GM credit approval tests."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_gm = cls._make_user(
            'gm',
            [
                'base.group_user',
                'gm_credit_approval.group_sale_gm',
            ],
        )
        cls.credit_partner = cls._make_credit_partner()

    @classmethod
    def _make_credit_partner(cls, credit_amount=100, credit_days=30, **extra_vals):
        vals = {
            'name': 'Credit Customer %s' % cls.suffix,
            'sale_cluster_id': cls.cluster.id,
            'sale_division_id': cls.division.id,
            'sale_region_id': cls.region.id,
            'payment_method': 'credit',
            'credit_amount': credit_amount,
            'credit_days': credit_days,
        }
        vals.update(extra_vals)
        return cls._create_test_partner(**vals)

    def _create_credit_order(self, price_unit=500.0, state='draft', **extra_vals):
        order = self._create_sale_order(
            partner_id=self.credit_partner.id,
            sale_payment_method='credit',
            credit_amount=self.credit_partner.credit_amount,
            credit_days=self.credit_partner.credit_days,
            credit_diff=(
                self.credit_partner.credit_amount
                - self.credit_partner.due_amount
            ),
            **extra_vals,
        )
        self._add_order_line(order, price_unit=price_unit)
        if state != 'draft':
            order.sudo().write({'state': state})
        return order

    def _advance_to_rsm_approved(self, order):
        self._sale_order_as_user(self.user_rsm).browse(
            order.id
        ).action_rsm_approve()
        return self.SaleOrder.browse(order.id)

    def _credit_request_domain(self):
        return [
            ('credit_approval_state', '=', 'waiting'),
            ('sale_payment_method', '=', 'credit'),
        ]
