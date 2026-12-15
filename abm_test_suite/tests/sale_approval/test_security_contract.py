# -*- coding: utf-8 -*-
"""Regression locks on groups, ACL rows, and record rules for SO approval."""
import ast

from odoo.tests.common import SavepointCase, tagged


def _normalize_domain(domain_text):
    """Compare ir.rule domain_force strings regardless of whitespace."""
    if not domain_text:
        return None
    text = domain_text.strip().replace('user.id', '1')
    return ast.literal_eval(text)


@tagged('post_install', '-at_install', 'abm_test_suite', 'sale_approval')
class TestSaleApprovalSecurityContract(SavepointCase):
    """Fails when approval-related security XML or pipeline states drift."""

    # (access record xmlid from module CSV, read, write, create, unlink)
    # Lock module-defined ACL rows; other addons may add extra rows for the same group.
    _EXPECTED_ACCESS_XMLIDS = (
        ('sales_security.access_sale_order_create_so', (1, 1, 1, 0)),
        ('sales_security.access_sale_order_line_create_so', (1, 1, 1, 0)),
        ('sale_approval_core.access_sale_order_accounting', (1, 1, 0, 0)),
        ('sale_approval_core.access_sale_order_line_accounting', (1, 1, 0, 0)),
        ('sale_approval_core.access_sale_order_rsm', (1, 1, 0, 0)),
        ('sale_approval_core.access_sale_order_line_rsm', (1, 1, 0, 0)),
        ('sale_approval_core.access_sale_order_agm', (1, 1, 0, 0)),
        ('sale_approval_core.access_sale_order_line_agm', (1, 1, 0, 0)),
        ('sale_approval_core.access_sale_order_approval_support', (1, 1, 0, 0)),
        ('sale_approval_core.access_sale_order_line_approval_support', (1, 1, 1, 1)),
        ('gm_credit_approval.access_sale_order_gm', (1, 1, 0, 0)),
        ('gm_credit_approval.access_sale_order_line_gm', (1, 1, 0, 0)),
    )

    _EXPECTED_GROUPS = (
        'sales_security.group_create_so',
        'sales_security.group_confirm_so',
        'sales_security.group_sale_order_accounting_clearance',
        'sale_approval_core.group_sale_rsm',
        'sale_approval_core.group_sale_agm',
        'sale_approval_core.group_sale_approval_support',
        'gm_credit_approval.group_sale_gm',
    )

    _EXPECTED_PIPELINE_STATES = (
        'draft',
        'rsm_approved',
        'agm_approved',
        'approve1',
    )

    # (rule_xmlid, normalized domain)
    _EXPECTED_RECORD_RULES = (
        (
            'sale_approval_rsm.sale_order_rule_rsm_zone',
            [('sale_region_id.rsm_employee_id.user_id', '=', 1)],
        ),
        (
            'sale_approval_rsm.sale_order_line_rule_rsm_zone',
            [('order_id.sale_region_id.rsm_employee_id.user_id', '=', 1)],
        ),
        (
            'sale_approval_agm.sale_order_rule_agm_cluster',
            [('sale_cluster_id.agm_employee_id.user_id', '=', 1)],
        ),
        (
            'sale_approval_agm.sale_order_line_rule_agm_cluster',
            [('order_id.sale_cluster_id.agm_employee_id.user_id', '=', 1)],
        ),
        (
            'sale_approval_core.sale_order_rule_approval_support',
            [(1, '=', 1)],
        ),
        (
            'sale_approval_core.sale_order_line_rule_approval_support',
            [(1, '=', 1)],
        ),
        (
            'sales_security.sale_order_rule_create_so_territory',
            [('sale_territory_id.so_employee_id.user_id', '=', 1)],
        ),
        (
            'sales_security.sale_order_line_rule_create_so_territory',
            [('order_id.sale_territory_id.so_employee_id.user_id', '=', 1)],
        ),
    )

    def test_approval_security_groups_exist(self):
        for xmlid in self._EXPECTED_GROUPS:
            group = self.env.ref(xmlid, raise_if_not_found=False)
            self.assertTrue(group, 'Missing security group %s' % xmlid)

    def test_sale_order_pipeline_states_registered(self):
        selection = dict(self.env['sale.order']._fields['state'].selection)
        for state in self._EXPECTED_PIPELINE_STATES:
            self.assertIn(
                state,
                selection,
                'sale.order.state must include pipeline state %s' % state,
            )

    def test_model_access_matrix_for_approval_groups(self):
        for access_xmlid, expected in self._EXPECTED_ACCESS_XMLIDS:
            row = self.env.ref(access_xmlid, raise_if_not_found=False)
            self.assertTrue(
                row,
                'Missing ACL record %s (module security CSV drift?)' % access_xmlid,
            )
            actual = (
                int(row.perm_read),
                int(row.perm_write),
                int(row.perm_create),
                int(row.perm_unlink),
            )
            self.assertEqual(
                actual,
                expected,
                'ACL drift on %s: expected %s got %s'
                % (access_xmlid, expected, actual),
            )

    def test_zone_and_support_record_rules_unchanged(self):
        for rule_xmlid, expected_domain in self._EXPECTED_RECORD_RULES:
            rule = self.env.ref(rule_xmlid, raise_if_not_found=False)
            self.assertTrue(rule, 'Missing record rule %s' % rule_xmlid)
            actual = _normalize_domain(rule.domain_force)
            self.assertEqual(
                actual,
                expected_domain,
                'Record rule domain drift on %s' % rule_xmlid,
            )
