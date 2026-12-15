# -*- coding: utf-8 -*-
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import SaleApprovalCommon


@tagged('post_install', '-at_install')
class TestSaleApprovalEditAccess(SaleApprovalCommon):
    """Write / line access by group and approval state."""

    def test_officer_can_edit_in_draft(self):
        order = self._create_sale_order()
        order_officer = self._sale_order_as_user(self.user_officer).browse(order.id)
        self.assertTrue(order_officer.current_user_can_edit)
        order_officer.write({'note': 'officer note'})

    def test_officer_cannot_edit_after_rsm_approved(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        order_officer = self._sale_order_as_user(self.user_officer).browse(order.id)
        self.assertFalse(order_officer.current_user_can_edit)
        with self.assertRaises(AccessError):
            order_officer.write({'note': 'blocked'})

    def test_officer_cannot_add_line_after_rsm_approved(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        line_env = self._sale_order_line_as_user(self.user_officer)
        with self.assertRaises(AccessError):
            line_env.create({
                'order_id': order.id,
                'product_id': self.product.id,
                'product_uom_qty': 1.0,
                'product_uom': self.product.uom_id.id,
                'price_unit': 50.0,
            })

    def test_rsm_can_edit_in_rsm_approved(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        order_rsm = self._sale_order_as_user(self.user_rsm).browse(order.id)
        self.assertTrue(order_rsm.current_user_can_edit)
        order_rsm.write({'note': 'rsm adjustment'})

    def test_rsm_cannot_edit_in_agm_approved(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'agm_approved'})
        order_rsm = self._sale_order_as_user(self.user_rsm).browse(order.id)
        self.assertFalse(order_rsm.current_user_can_edit)
        with self.assertRaises(AccessError):
            order_rsm.write({'note': 'blocked'})

    def test_agm_can_edit_in_rsm_and_agm_approved(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        self.assertTrue(order_agm.current_user_can_edit)
        order_agm.write({'note': 'agm in rsm state'})

        order.sudo().write({'state': 'agm_approved'})
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        self.assertTrue(order_agm.current_user_can_edit)
        order_agm.write({'note': 'agm in agm state'})

    def test_agm_cannot_edit_in_approve1(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'approve1'})
        order_agm = self._sale_order_as_user(self.user_agm).browse(order.id)
        self.assertFalse(order_agm.current_user_can_edit)
        with self.assertRaises(AccessError):
            order_agm.write({'note': 'blocked'})

    def test_accounting_can_edit_in_approve1(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'approve1'})
        order_acc = self._sale_order_as_user(self.user_accounting).browse(order.id)
        self.assertTrue(order_acc.current_user_can_edit)
        order_acc.write({'note': 'accounting note'})

    def test_officer_cannot_edit_in_approve1(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'approve1'})
        order_officer = self._sale_order_as_user(self.user_officer).browse(order.id)
        with self.assertRaises(AccessError):
            order_officer.write({'note': 'blocked'})

    def test_officer_cannot_write_order_line_in_approve1(self):
        order = self._create_sale_order()
        line = self._add_order_line(order)
        order.sudo().write({'state': 'approve1'})
        line_officer = self._sale_order_line_as_user(self.user_officer).browse(line.id)
        with self.assertRaises(AccessError):
            line_officer.write({'product_uom_qty': 2.0})

    def test_accounting_can_write_order_line_in_approve1(self):
        order = self._create_sale_order()
        line = self._add_order_line(order)
        order.sudo().write({'state': 'approve1'})
        line_acc = self._sale_order_line_as_user(self.user_accounting).browse(line.id)
        line_acc.write({'product_uom_qty': 2.0})
        line = self.SaleOrderLine.browse(line.id)
        self.assertEqual(line.product_uom_qty, 2.0)

    def test_agm_can_read_order_lines_without_salesman_group(self):
        order = self._create_sale_order()
        line = self._add_order_line(order)
        order.sudo().write({'state': 'rsm_approved'})
        lines = self._sale_order_line_as_user(self.user_agm).search([
            ('order_id', '=', order.id),
        ])
        self.assertIn(line, lines)
        order_data = self._sale_order_as_user(self.user_agm).browse(
            order.id
        ).read(['order_line'])[0]
        self.assertIn(line.id, order_data['order_line'])

    def test_rsm_can_read_order_lines_without_salesman_group(self):
        order = self._create_sale_order()
        line = self._add_order_line(order)
        order.sudo().write({'state': 'rsm_approved'})
        lines = self._sale_order_line_as_user(self.user_rsm).search([
            ('order_id', '=', order.id),
        ])
        self.assertIn(line, lines)

    def test_rsm_edit_requires_rsm_group_even_when_assigned(self):
        order = self._create_sale_order()
        order.sudo().write({'state': 'rsm_approved'})
        base_user = self.env.ref('base.group_user')
        self.user_rsm.sudo().write({'groups_id': [(6, 0, base_user.id)]})
        order_rsm = self._sale_order_as_user(self.user_rsm).browse(order.id)
        self.assertFalse(order_rsm._user_can_edit_order())

    def test_user_can_edit_order_helper_matrix(self):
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
        ]
        for user, state, expected in checks:
            order.sudo().write({'state': state})
            order = self.SaleOrder.browse(order.id)
            result = self.env(user=user.id)['sale.order'].browse(
                order.id
            )._user_can_edit_order(user)
            self.assertEqual(
                result,
                expected,
                'user=%s state=%s expected=%s got=%s'
                % (user.login, state, expected, result),
            )
