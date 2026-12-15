# -*- coding: utf-8 -*-
"""Behaviour regression for multilevel SO approval, visibility, and edit guards."""
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import SaleApprovalCommon


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_approval')
class TestSaleMultilevelApprovalWorkflow(SaleApprovalCommon):
    """End-to-end state transitions and role gates."""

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

    def test_rsm_and_agm_user_ids_follow_zone_assignment(self):
        order = self._create_sale_order()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.rsm_user_id, self.user_rsm)
        self.assertEqual(order.agm_user_id, self.user_agm)

    def test_approve_actions_enforce_group_and_zone(self):
        order = self._create_sale_order()
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_officer).browse(
                order.id
            ).action_rsm_approve()
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_rsm_group_only).browse(
                order.id
            ).action_rsm_approve()

        order.sudo().write({'state': 'rsm_approved'})
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_rsm).browse(
                order.id
            ).action_agm_approve()

    def test_audit_approve_only_from_agm_approved(self):
        order = self._create_sale_order()
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_audit).browse(order.id).action_approve()
        order.sudo().write({'state': 'rsm_approved'})
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_audit).browse(order.id).action_approve()

    def test_can_approve_flags_respect_assignment(self):
        order = self._create_sale_order()
        order_rsm = self._sale_order_as_user(self.user_rsm).browse(order.id)
        order_other_rsm = self._sale_order_as_user(
            self.user_rsm_group_only
        ).browse(order.id)
        self.assertTrue(order_rsm.can_rsm_approve)
        self.assertFalse(order_other_rsm.can_rsm_approve)

        order.sudo().write({'state': 'rsm_approved'})
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        order_rsm = self._sale_order_as_user(self.user_rsm).browse(order.id)
        self.assertTrue(order_agm.can_agm_approve)
        self.assertFalse(order_rsm.can_agm_approve)


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_approval')
class TestSaleMultilevelApprovalVisibility(SaleApprovalCommon):
    """Record-rule visibility for RSM, AGM, and approval support."""

    def test_rsm_sees_only_own_region_orders(self):
        order = self._create_sale_order()
        other_region = self.Region.create({
            'name': 'ABM Other Region %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': self.cluster.id,
            'sale_division_id': self.division.id,
            'rsm_employee_id': self.emp_other.id,
        })
        other_partner = self._create_test_partner(
            name='ABM Other Customer %s' % self.suffix,
            sale_cluster_id=self.cluster.id,
            sale_region_id=other_region.id,
        )
        other_order = self._create_sale_order(partner_id=other_partner.id)

        visible = self._sale_order_as_user(self.user_rsm).search([
            ('id', 'in', [order.id, other_order.id]),
        ])
        self.assertIn(order, visible)
        self.assertNotIn(other_order, visible)

    def test_agm_sees_cluster_orders_and_reads_lines_without_salesman(self):
        order = self._create_sale_order()
        line = self._add_order_line(order)
        order.sudo().write({'state': 'rsm_approved'})
        lines = self._sale_order_line_as_user(self.user_agm).search([
            ('order_id', '=', order.id),
        ])
        self.assertIn(line, lines)

    def test_approval_support_sees_all_regions_and_can_approve(self):
        order = self._create_sale_order()
        other_region = self.Region.create({
            'name': 'ABM Support Region %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': self.cluster.id,
            'sale_division_id': self.division.id,
            'rsm_employee_id': self.emp_other.id,
        })
        other_partner = self._create_test_partner(
            name='ABM Support Customer %s' % self.suffix,
            sale_cluster_id=self.cluster.id,
            sale_region_id=other_region.id,
        )
        other_order = self._create_sale_order(partner_id=other_partner.id)

        support_orders = self._sale_order_as_user(self.user_support).search([
            ('id', 'in', [order.id, other_order.id]),
        ])
        self.assertEqual(len(support_orders), 2)

        order_support = self._sale_order_as_user(self.user_support).browse(order.id)
        order_support.action_rsm_approve()
        order_support = self._sale_order_as_user(self.user_support).browse(order.id)
        order_support.action_agm_approve()
        self.assertEqual(
            self.SaleOrder.browse(order.id).state,
            'agm_approved',
        )


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_approval')
class TestSaleMultilevelApprovalEditAccess(SaleApprovalCommon):
    """Server-side write guards on sale.order and sale.order.line."""

    def test_user_can_edit_order_policy_matrix(self):
        order = self._create_sale_order()
        checks = [
            (self.user_officer, 'draft', True),
            (self.user_officer, 'rsm_approved', False),
            (self.user_officer, 'agm_approved', False),
            (self.user_officer, 'approve1', False),
            (self.user_rsm, 'draft', False),
            (self.user_rsm, 'rsm_approved', True),
            (self.user_rsm, 'agm_approved', False),
            (self.user_agm, 'rsm_approved', True),
            (self.user_agm, 'agm_approved', True),
            (self.user_accounting, 'approve1', True),
            (self.user_support, 'approve1', True),
            (self.user_support, 'sale', False),
        ]
        for user, state, expected in checks:
            order.sudo().write({'state': state})
            result = self.env(user=user.id)['sale.order'].browse(
                order.id
            )._user_can_edit_order(user)
            self.assertEqual(
                result,
                expected,
                'edit policy drift: user=%s state=%s expected=%s got=%s'
                % (user.login, state, expected, result),
            )

    def test_officer_blocked_after_rsm_approved_write(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        order_officer = self._sale_order_as_user(self.user_officer).browse(order.id)
        with self.assertRaises(AccessError):
            order_officer.write({'note': 'blocked after submit'})

    def test_accounting_edits_lines_in_approve1_only(self):
        order = self._create_sale_order()
        line = self._add_order_line(order)
        order.sudo().write({'state': 'approve1'})

        line_officer = self._sale_order_line_as_user(self.user_officer).browse(
            line.id
        )
        with self.assertRaises(AccessError):
            line_officer.write({'product_uom_qty': 2.0})

        line_acc = self._sale_order_line_as_user(self.user_accounting).browse(
            line.id
        )
        line_acc.write({'product_uom_qty': 2.0})
        self.assertEqual(
            self.SaleOrderLine.browse(line.id).product_uom_qty,
            2.0,
        )

    def test_rsm_and_agm_can_write_in_allowed_states(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        self._sale_order_as_user(self.user_rsm).browse(order.id).write({
            'note': 'rsm note',
        })

        order.sudo().write({'state': 'agm_approved'})
        self._sale_order_as_user(self.user_agm).browse(order.id).write({
            'note': 'agm note',
        })
