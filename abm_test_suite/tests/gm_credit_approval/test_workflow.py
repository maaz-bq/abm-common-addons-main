# -*- coding: utf-8 -*-
"""GM credit exception workflow on top of multilevel SO approval."""
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import GmCreditApprovalCommon


@tagged(
    'post_install', '-at_install',
    'abm_test_suite', 'gm_credit_approval', 'sale_approval',
)
class TestGmCreditApprovalWorkflow(GmCreditApprovalCommon):
    """Credit limit bypass path: AGM request → GM approve → continue pipeline."""

    def _credit_order_rsm_approved(self, **kwargs):
        """Reach rsm_approved via RSM approve so zone fields and rules stay consistent."""
        order = self._create_credit_order(state='draft', **kwargs)
        return self._advance_to_rsm_approved(order)

    def test_agm_approve_blocked_when_credit_over_limit_without_gm(self):
        order = self._credit_order_rsm_approved()
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        self.assertTrue(order_agm.credit_check_blocked)
        self.assertTrue(order_agm.can_request_credit_approval)
        with self.assertRaises(ValidationError):
            order_agm.action_agm_approve()

    def test_request_sets_waiting_and_stamps_requester(self):
        order = self._credit_order_rsm_approved()
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_request_credit_approval()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.credit_approval_state, 'waiting')
        self.assertEqual(order.credit_request_user_id, self.user_agm)
        self.assertTrue(order.credit_request_date)

    def test_gm_approve_unblocks_agm_and_full_pipeline_to_approve1(self):
        order = self._create_credit_order(state='draft')
        order = self._advance_to_rsm_approved(order)

        order_gm = self._sale_order_as_user(self.user_gm).browse(order.id)
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        self.assertFalse(order_gm.can_credit_approve)
        order_agm.action_request_credit_approval()
        order_gm = self._sale_order_as_user(self.user_gm).browse(order.id)
        self.assertTrue(order_gm.can_credit_approve)
        self.assertTrue(order_gm.can_credit_reject)

        order_gm.action_credit_approve()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.credit_approval_state, 'approved')
        self.assertEqual(order.credit_approver_id, self.user_gm)

        order_agm.action_agm_approve()
        self.assertEqual(self.SaleOrder.browse(order.id).state, 'agm_approved')

        self._sale_order_as_user(self.user_audit).browse(order.id).action_approve()
        self.assertEqual(self.SaleOrder.browse(order.id).state, 'approve1')

    def test_gm_reject_allows_agm_to_request_again(self):
        order = self._credit_order_rsm_approved()
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        order_agm.action_request_credit_approval()
        self._sale_order_as_user(self.user_gm).browse(order.id).action_credit_reject()
        order = self.SaleOrder.browse(order.id)
        self.assertEqual(order.credit_approval_state, 'rejected')
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        self.assertTrue(order_agm.can_request_credit_approval)
        order_agm.action_request_credit_approval()
        self.assertEqual(
            self.SaleOrder.browse(order.id).credit_approval_state,
            'waiting',
        )

    def test_gm_approve_requires_waiting_state(self):
        order = self._credit_order_rsm_approved()
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_gm).browse(
                order.id
            ).action_credit_approve()

    def test_gm_approve_requires_gm_group(self):
        order = self._credit_order_rsm_approved()
        self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).action_request_credit_approval()
        with self.assertRaises(AccessError):
            self._sale_order_as_user(self.user_agm).browse(
                order.id
            ).action_credit_approve()

    def test_request_requires_assigned_agm_and_blocked_credit(self):
        order = self._credit_order_rsm_approved()
        other_cluster = self.Cluster.create({
            'name': 'ABM GM Other Cluster %s' % self.suffix,
            'country_id': self.country.id,
            'agm_employee_id': self.emp_other.id,
        })
        other_region = self.Region.create({
            'name': 'ABM GM Other Region %s' % self.suffix,
            'country_id': self.country.id,
            'sale_cluster_id': other_cluster.id,
            'sale_division_id': self.division.id,
        })
        other_agm = self._make_user(
            'agm_gm_other',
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

        within_limit = self._credit_order_rsm_approved(price_unit=50.0)
        with self.assertRaises(UserError):
            self._sale_order_as_user(self.user_agm).browse(
                within_limit.id
            ).action_request_credit_approval()

    def test_within_credit_limit_skips_gm_path(self):
        order = self._credit_order_rsm_approved(price_unit=50.0)
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        self.assertFalse(order_agm.credit_check_blocked)
        self.assertFalse(order_agm.can_request_credit_approval)
        order_agm.action_agm_approve()
        self.assertEqual(self.SaleOrder.browse(order.id).state, 'agm_approved')
