# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import GmCreditApprovalCommon


@tagged('post_install', '-at_install')
class TestCreditApprovalWorkflow(GmCreditApprovalCommon):
    """GM credit approval request, approve, reject, and pipeline."""

    def test_request_sets_waiting_and_audit_fields(self):
        order = self._create_credit_order(state='rsm_approved')
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_request_credit_approval()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.credit_approval_state, 'waiting')
        self.assertEqual(order.credit_request_user_id, self.user_agm)
        self.assertTrue(order.credit_request_date)

    def test_request_requires_assigned_agm(self):
        order = self._create_credit_order(state='rsm_approved')
        other_cluster = self.Cluster.create({
            'name': 'Other Cluster CR %s' % self.suffix,
            'country_id': self.country.id,
            'agm_employee_id': self.emp_other.id,
        })
        other_region = self.Region.create({
            'name': 'Other Region CR %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': other_cluster.id,
            'sale_division_id': self.division.id,
        })
        other_agm = self._make_user(
            'agm_other',
            [
                'base.group_user',
                'sale_approval_core.group_sale_agm',
            ],
            employee=self.emp_other,
        )
        other_cluster.write({'agm_employee_id': self.emp_other.id})
        with self.assertRaises(AccessError):
            self._sale_order_as_user(other_agm).browse(
                order.id
            ).action_request_credit_approval()

    def test_request_requires_credit_blocked(self):
        order = self._create_credit_order(
            price_unit=50.0, state='rsm_approved',
        )
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_agm).browse(
                order.id
            ).action_request_credit_approval()

    def test_request_not_allowed_when_already_approved(self):
        order = self._create_credit_order(state='rsm_approved')
        order.sudo().write({'credit_approval_state': 'approved'})
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_agm).browse(
                order.id
            ).action_request_credit_approval()

    def test_re_request_after_rejected(self):
        order = self._create_credit_order(state='rsm_approved')
        order_as_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        order_as_agm.action_request_credit_approval()
        self._sale_order_as_user(self.user_gm).browse(
            order.id
        ).action_credit_reject()
        order_as_agm.action_request_credit_approval()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.credit_approval_state, 'waiting')

    def test_gm_approve_sets_approved_and_unblocks_agm_approve(self):
        order = self._create_credit_order(state='rsm_approved')
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_request_credit_approval()
        self._sale_order_as_user(self.user_gm).browse(
            order.id
        ).action_credit_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.credit_approval_state, 'approved')
        self.assertEqual(order.credit_approver_id, self.user_gm)
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_agm_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'agm_approved')

    def test_gm_approve_requires_gm_group(self):
        order = self._create_credit_order(state='rsm_approved')
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_request_credit_approval()
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_agm).browse(
                order.id
            ).action_credit_approve()

    def test_gm_approve_requires_waiting_state(self):
        order = self._create_credit_order(state='rsm_approved')
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_gm).browse(
                order.id
            ).action_credit_approve()

    def test_gm_reject_sets_rejected(self):
        order = self._create_credit_order(state='rsm_approved')
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_request_credit_approval()
        self._sale_order_as_user(self.user_gm).browse(
            order.id
        ).action_credit_reject()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.credit_approval_state, 'rejected')
        self.assertEqual(order.credit_approver_id, self.user_gm)

    def test_full_pipeline_with_gm_credit_approval(self):
        order = self._create_credit_order(state='draft')
        order = self._advance_to_rsm_approved(order)
        self.assertEqual(order.state, 'rsm_approved')

        with self.assertRaises(ValidationError):
            with self.env.cr.savepoint():
                self._sale_order_as_user(self.user_agm).browse(
                    order.id
                ).action_agm_approve()

        order_as_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        order_as_agm.action_request_credit_approval()
        self._sale_order_as_user(self.user_gm).browse(
            order.id
        ).action_credit_approve()

        order_as_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        order_as_agm.action_agm_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'agm_approved')

        self._sale_order_as_user(self.user_audit).browse(
            order.id
        ).action_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.state, 'approve1')
