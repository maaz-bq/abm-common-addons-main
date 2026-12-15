# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import GmCreditApprovalCommon


@tagged('post_install', '-at_install')
class TestCreditApprovalVisibility(GmCreditApprovalCommon):
    """Record-rule scoped visibility for credit approval request list."""

    def _mark_waiting(self, order):
        order.sudo().write({
            'credit_approval_state': 'waiting',
            'sale_payment_method': 'credit',
        })

    def test_rsm_sees_only_own_region_waiting_orders(self):
        order = self._create_credit_order(state='rsm_approved')
        self._mark_waiting(order)

        other_region = self.Region.create({
            'name': 'Other Region VIS %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': self.cluster.id,
            'sale_division_id': self.division.id,
            'rsm_employee_id': self.emp_other.id,
        })
        other_partner = self._create_test_partner(
            name='Other VIS Customer %s' % self.suffix,
            sale_cluster_id=self.cluster.id,
            sale_region_id=other_region.id,
            payment_method='credit',
            credit_amount=100,
            credit_days=30,
        )
        other_order = self._create_sale_order(
            partner_id=other_partner.id,
            sale_payment_method='credit',
            credit_amount=100,
            credit_days=30,
            credit_diff=100,
            state='rsm_approved',
        )
        self._mark_waiting(other_order)

        visible = self._sale_order_as_user(self.user_rsm).search(
            self._credit_request_domain() + [
                ('id', 'in', [order.id, other_order.id]),
            ]
        )
        self.assertIn(order, visible)
        self.assertNotIn(other_order, visible)

    def test_gm_sees_all_regions_waiting_orders(self):
        order = self._create_credit_order(state='rsm_approved')
        self._mark_waiting(order)

        other_region = self.Region.create({
            'name': 'Other Region GM %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': self.cluster.id,
            'sale_division_id': self.division.id,
            'rsm_employee_id': self.emp_other.id,
        })
        other_partner = self._create_test_partner(
            name='Other GM Customer %s' % self.suffix,
            sale_cluster_id=self.cluster.id,
            sale_region_id=other_region.id,
            payment_method='credit',
            credit_amount=100,
            credit_days=30,
        )
        other_order = self._create_sale_order(
            partner_id=other_partner.id,
            sale_payment_method='credit',
            credit_amount=100,
            credit_days=30,
            credit_diff=100,
            state='rsm_approved',
        )
        self._mark_waiting(other_order)

        visible = self._sale_order_as_user(self.user_gm).search(
            self._credit_request_domain() + [
                ('id', 'in', [order.id, other_order.id]),
            ]
        )
        self.assertIn(order, visible)
        self.assertIn(other_order, visible)

    def test_agm_sees_only_own_cluster_waiting_orders(self):
        order = self._create_credit_order(state='rsm_approved')
        self._mark_waiting(order)

        other_cluster = self.Cluster.create({
            'name': 'Other Cluster VIS %s' % self.suffix,
            'country_id': self.country.id,
            'agm_employee_id': self.emp_other.id,
        })
        other_region = self.Region.create({
            'name': 'Other Region AGM %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': other_cluster.id,
            'sale_division_id': self.division.id,
        })
        other_partner = self._create_test_partner(
            name='Other AGM Customer %s' % self.suffix,
            sale_cluster_id=other_cluster.id,
            sale_region_id=other_region.id,
            payment_method='credit',
            credit_amount=100,
            credit_days=30,
        )
        other_order = self._create_sale_order(
            partner_id=other_partner.id,
            sale_payment_method='credit',
            credit_amount=100,
            credit_days=30,
            credit_diff=100,
            state='rsm_approved',
        )
        self._mark_waiting(other_order)

        visible = self._sale_order_as_user(self.user_agm).search(
            self._credit_request_domain() + [
                ('id', 'in', [order.id, other_order.id]),
            ]
        )
        self.assertIn(order, visible)
        self.assertNotIn(other_order, visible)
