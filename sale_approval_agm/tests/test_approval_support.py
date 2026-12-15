# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import SaleApprovalCommon


@tagged('post_install', '-at_install')
class TestSaleApprovalSupport(SaleApprovalCommon):
    """Approval Support group bypasses zone assignment for view/approve/edit."""

    def test_support_sees_orders_outside_assigned_zones(self):
        order = self._create_sale_order()
        other_region = self.Region.create({
            'name': 'Support Other Region %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': self.cluster.id,
            'sale_division_id': self.division.id,
            'rsm_employee_id': self.emp_other.id,
        })
        other_partner = self._create_test_partner(
            name='Support Other Customer %s' % self.suffix,
            sale_cluster_id=self.cluster.id,
            sale_region_id=other_region.id,
        )
        other_order = self._create_sale_order(partner_id=other_partner.id)

        visible = self._sale_order_as_user(self.user_support).search([
            ('id', 'in', [order.id, other_order.id]),
        ])
        self.assertIn(order, visible)
        self.assertIn(other_order, visible)

    def test_support_can_rsm_and_agm_approve_without_assignment(self):
        order = self._create_sale_order()
        order_support = self._sale_order_as_user(self.user_support).browse(order.id)

        self.assertTrue(order_support.can_rsm_approve)
        order_support.action_rsm_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'rsm_approved')

        order_support = self._sale_order_as_user(self.user_support).browse(order.id)
        self.assertTrue(order_support.can_agm_approve)
        order_support.action_agm_approve()
        self.assertEqual(self.SaleOrder.browse(order.id).state, 'agm_approved')

    def test_support_can_edit_pipeline_states(self):
        order = self._create_sale_order()
        checks = [
            'draft',
            'rsm_approved',
            'agm_approved',
            'approve1',
        ]
        for state in checks:
            order.sudo().write({'state': state})
            order_support = self._sale_order_as_user(self.user_support).browse(
                order.id
            )
            self.assertTrue(
                order_support.current_user_can_edit,
                'support should edit in state %s' % state,
            )
            order_support.write({'note': 'support note in %s' % state})

    def test_support_cannot_edit_after_sale_state(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'sale'})
        order_support = self._sale_order_as_user(self.user_support).browse(order.id)
        self.assertFalse(order_support.current_user_can_edit)
        with self.assertRaises(AccessError):
            order_support.write({'note': 'blocked'})

    def test_rsm_still_requires_assignment_without_support(self):
        order = self._create_sale_order()
        with self.assertRaises(AccessError):
            self._sale_order_as_user(
                self.user_rsm_group_only
            ).browse(order.id).action_rsm_approve()
