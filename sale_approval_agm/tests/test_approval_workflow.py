# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import SaleApprovalCommon


@tagged('post_install', '-at_install')
class TestSaleApprovalWorkflow(SaleApprovalCommon):
    """State transitions and approve actions per role."""

    def test_full_pipeline_draft_to_approve1(self):
        order = self._create_sale_order()
        self.assertEqual(order.state, 'draft')

        self._sale_order_as_user(self.user_rsm).browse(order.id).action_rsm_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'rsm_approved')

        self._sale_order_as_user(self.user_agm).browse(order.id).action_agm_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'agm_approved')

        self._sale_order_as_user(self.user_audit).browse(order.id).action_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'approve1')

    def test_can_rsm_approve_only_assigned_rsm_in_draft(self):
        order = self._create_sale_order()
        order_rsm = self._sale_order_as_user(self.user_rsm).browse(order.id)
        order_other = self._sale_order_as_user(self.user_rsm_group_only).browse(order.id)

        self.assertTrue(order_rsm.can_rsm_approve)
        self.assertFalse(order_other.can_rsm_approve)

    def test_can_agm_approve_only_assigned_agm_after_rsm(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        order_rsm = self._sale_order_as_user(self.user_rsm).browse(order.id)

        self.assertTrue(order_agm.can_agm_approve)
        self.assertFalse(order_rsm.can_agm_approve)

    def test_rsm_approve_requires_draft(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_rsm).browse(order.id).action_rsm_approve()

    def test_rsm_approve_requires_group(self):
        order = self._create_sale_order()
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_officer).browse(order.id).action_rsm_approve()

    def test_rsm_approve_requires_zone_assignment(self):
        order = self._create_sale_order()
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_rsm_group_only).browse(order.id).action_rsm_approve()

    def test_agm_approve_requires_rsm_approved_state(self):
        order = self._create_sale_order()
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_agm).browse(order.id).action_agm_approve()

    def test_agm_approve_requires_assigned_agm(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_rsm).browse(order.id).action_agm_approve()

    def test_audit_approve_requires_agm_approved(self):
        order = self._create_sale_order()
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_audit).browse(order.id).action_approve()

        order.sudo().write({'state': 'rsm_approved'})
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_audit).browse(order.id).action_approve()

    def test_rsm_user_id_and_agm_user_id_from_zone(self):
        order = self._create_sale_order()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.rsm_user_id, self.user_rsm)
        self.assertEqual(order.agm_user_id, self.user_agm)

    def test_rsm_record_rule_visibility(self):
        order = self._create_sale_order()
        other_region = self.Region.create({
            'name': 'Other Region %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': self.cluster.id,
            'sale_division_id': self.division.id,
            'rsm_employee_id': self.emp_other.id,
        })
        other_partner = self._create_test_partner(
            name='Other Customer %s' % self.suffix,
            sale_cluster_id=self.cluster.id,
            sale_region_id=other_region.id,
        )
        other_order = self._create_sale_order(partner_id=other_partner.id)

        visible = self._sale_order_as_user(self.user_rsm).search([
            ('id', 'in', [order.id, other_order.id]),
        ])
        self.assertIn(order, visible)
        self.assertNotIn(other_order, visible)
