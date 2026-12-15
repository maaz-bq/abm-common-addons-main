# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import SaleApprovalCommon


@tagged('post_install', '-at_install')
class TestSaleApprovalAgmRecordRule(SaleApprovalCommon):
    """AGM users only see orders in clusters where they are the assigned AGM."""

    def test_agm_record_rule_visibility(self):
        order = self._create_sale_order()
        other_cluster = self.Cluster.create({
            'name': 'Other Cluster %s' % self.suffix,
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
        )
        other_order = self._create_sale_order(partner_id=other_partner.id)

        visible = self._sale_order_as_user(self.user_agm).search([
            ('id', 'in', [order.id, other_order.id]),
        ])
        self.assertIn(order, visible)
        self.assertNotIn(other_order, visible)
