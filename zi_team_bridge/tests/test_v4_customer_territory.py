# -*- coding: utf-8 -*-
import uuid

from odoo.osv import expression
from odoo.tests import tagged
from odoo.tests.common import SavepointCase

from odoo.addons.zi_team_bridge.controllers.v4_customer import TeamV4CustomerController


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestV4CustomerCreateType(SavepointCase):

    def test_customer_type_is_accepted_on_create_payload(self):
        if 'mobile_customer_type' not in self.env['res.partner']._fields:
            self.skipTest('mobile_customer_type is not installed')
        api = TeamV4CustomerController()
        code, err = api._customer_type_code(self.env, {'customer_type': 'plumber'})
        self.assertFalse(err)
        self.assertEqual(code, 'plumber')
        code, err = api._customer_type_code(self.env, {})
        self.assertEqual(code, 'retail')
        code, err = api._customer_type_code(self.env, {'customer_type': 'not-a-type'})
        self.assertEqual(err['status'], 400)
        self.assertEqual(err['response'], ['customer_type'])


@tagged('post_install', '-at_install', 'zi_team_bridge')
class TestV4CustomerTerritory(SavepointCase):

    def test_customer_domain_is_caller_so_territory(self):
        if 'sale.territory' not in self.env:
            self.skipTest('sale.territory is not installed')
        suffix = uuid.uuid4().hex[:8].upper()
        country = self.env['res.country'].search([], limit=1)
        self.assertTrue(country)
        cluster = self.env['sale.cluster'].create({
            'name': 'Cluster %s' % suffix,
            'country_id': country.id,
        })
        division = self.env['sale.division'].create({
            'name': 'Division %s' % suffix,
            'country_id': country.id,
            'sale_cluster_id': cluster.id,
        })
        region = self.env['sale.region'].create({
            'name': 'Region %s' % suffix,
            'country_id': country.id,
            'sale_cluster_id': cluster.id,
            'sale_division_id': division.id,
        })
        area = self.env['sale.area'].create({
            'name': 'Area %s' % suffix,
            'country_id': country.id,
            'sale_cluster_id': cluster.id,
            'sale_division_id': division.id,
            'sale_region_id': region.id,
        })
        zone = {
            'country_id': country.id,
            'sale_cluster_id': cluster.id,
            'sale_division_id': division.id,
            'sale_region_id': region.id,
            'sale_area_id': area.id,
        }
        own_territory = self.env['sale.territory'].create(dict(zone, name='Own %s' % suffix))
        other_territory = self.env['sale.territory'].create(dict(zone, name='Other %s' % suffix))

        user = self.env['res.users'].create({
            'name': 'SO %s' % suffix,
            'login': 'so_%s' % suffix.lower(),
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        employee = self.env['hr.employee'].create({
            'name': 'SO Employee %s' % suffix,
            'user_id': user.id,
        })
        own_territory.so_employee_id = employee

        def _customer(label, territory):
            vals = dict(zone, name='Customer %s %s' % (label, suffix), sale_territory_id=territory.id)
            if 'customer_rank' in self.env['res.partner']._fields:
                vals['customer_rank'] = 1
            if 'mobile_customer_type' in self.env['res.partner']._fields:
                vals['mobile_customer_type'] = 'retail'
            return self.env['res.partner'].create(vals)

        own = _customer('own', own_territory)
        other = _customer('other', other_territory)
        contact_vals = {
            'name': 'Contact %s' % suffix,
            'parent_id': own.id,
            'type': 'contact',
        }
        if 'mobile_customer_type' in self.env['res.partner']._fields:
            contact_vals['mobile_customer_type'] = 'retail'
        contact = self.env['res.partner'].create(contact_vals)

        domain = TeamV4CustomerController()._current_territory_domain(self.env(user=user.id))
        found = self.env['res.partner'].search(expression.AND([
            [('id', 'in', [own.id, other.id, contact.id])],
            domain,
        ]))
        self.assertIn(own, found)
        self.assertIn(contact, found)
        self.assertNotIn(other, found)

        stranger = self.env['res.users'].create({
            'name': 'No SO %s' % suffix,
            'login': 'noso_%s' % suffix.lower(),
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        self.env['hr.employee'].create({
            'name': 'No SO Employee %s' % suffix,
            'user_id': stranger.id,
        })
        empty = TeamV4CustomerController()._current_territory_domain(self.env(user=stranger.id))
        self.assertEqual(
            self.env['res.partner'].search(expression.AND([
                [('id', '=', own.id)],
                empty,
            ])),
            self.env['res.partner'],
        )
