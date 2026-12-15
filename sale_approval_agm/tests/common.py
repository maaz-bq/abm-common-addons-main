# -*- coding: utf-8 -*-
"""Shared fixtures for sale order RSM / AGM / Audit approval tests."""
import uuid

from odoo.addons.sales_designation.tests.common import SalesDesignationCommon


class SaleApprovalCommon(SalesDesignationCommon):
    """Zone hierarchy, designated employees, role users, and a zoned SO."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.SaleOrder = cls.env['sale.order']
        cls.SaleOrderLine = cls.env['sale.order.line']
        cls.Partner = cls.env['res.partner']
        cls.Product = cls.env['product.product']
        cls.Users = cls.env['res.users']

        cls.region.write({'rsm_employee_id': cls.emp_rsm.id})
        cls.cluster.write({'agm_employee_id': cls.emp_agm.id})

        cls.user_officer = cls._make_user(
            'officer',
            [
                'base.group_user',
                'sales_security.group_create_so',
            ],
        )
        cls.user_rsm = cls._make_user(
            'rsm',
            [
                'base.group_user',
                'sale_approval_core.group_sale_rsm',
            ],
            employee=cls.emp_rsm,
        )
        cls.user_agm = cls._make_user(
            'agm',
            [
                'base.group_user',
                'sale_approval_core.group_sale_agm',
            ],
            employee=cls.emp_agm,
        )
        cls.user_audit = cls._make_user(
            'audit',
            [
                'base.group_user',
                'sales_security.group_confirm_so',
            ],
        )
        cls.user_accounting = cls._make_user(
            'accounting',
            [
                'base.group_user',
                'sales_security.group_sale_order_accounting_clearance',
            ],
        )
        cls.user_rsm_group_only = cls._make_user(
            'rsm_nozone',
            [
                'base.group_user',
                'sale_approval_core.group_sale_rsm',
            ],
            employee=cls.emp_other,
        )
        cls.user_support = cls._make_user(
            'support',
            [
                'base.group_user',
                'sale_approval_core.group_sale_approval_support',
            ],
        )

        cls.partner = cls._create_test_partner(
            name='Approval Customer %s' % cls.suffix,
            sale_cluster_id=cls.cluster.id,
            sale_division_id=cls.division.id,
            sale_region_id=cls.region.id,
        )
        cls.product = cls._get_sale_product()

    @classmethod
    def _make_user(cls, login_suffix, group_xmlids, employee=None):
        group_ids = [cls.env.ref(xmlid).id for xmlid in group_xmlids]
        user = cls.Users.sudo().create({
            'name': 'Test %s %s' % (login_suffix, cls.suffix),
            'login': 'test_%s_%s' % (login_suffix, cls.suffix),
            'email': 'test_%s_%s@test.invalid' % (login_suffix, cls.suffix),
            'groups_id': [(6, 0, group_ids)],
        })
        if employee:
            employee.sudo().write({'user_id': user.id})
        return user

    @classmethod
    def _create_test_partner(cls, **vals):
        """Create partner in draft, then approve (zb_partner_approve blocks writes on approved)."""
        partner = cls.Partner.sudo().create(vals)
        if getattr(partner, 'state', None) == 'draft' and hasattr(partner, 'action_verify'):
            partner.action_verify()
        return partner

    @classmethod
    def _get_sale_product(cls):
        product = cls.Product.sudo().search([
            ('sale_ok', '=', True),
            ('type', '!=', 'service'),
        ], limit=1)
        if not product:
            product = cls.Product.sudo().create({
                'name': 'Test Product %s' % cls.suffix,
                'type': 'consu',
                'sale_ok': True,
                'list_price': 100.0,
            })
        return product

    def _create_sale_order(self, **extra_vals):
        vals = {
            'partner_id': self.partner.id,
        }
        vals.update(extra_vals)
        return self.SaleOrder.sudo().create(vals)

    def _add_order_line(self, order, **extra_vals):
        vals = {
            'order_id': order.id,
            'product_id': self.product.id,
            'product_uom_qty': 1.0,
            'product_uom': self.product.uom_id.id,
            'price_unit': 100.0,
        }
        vals.update(extra_vals)
        return self.SaleOrderLine.sudo().create(vals)

    def _as_user(self, user):
        """Return an Environment acting as the given user (Odoo 13: use env['model'])."""
        return self.env(user=user.id)

    def _sale_order_as_user(self, user, order=None):
        orders = self._as_user(user)['sale.order']
        return orders.browse(order.id) if order else orders

    def _sale_order_line_as_user(self, user, line=None):
        lines = self._as_user(user)['sale.order.line']
        return lines.browse(line.id) if line else lines
