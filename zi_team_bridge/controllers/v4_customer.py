# -*- coding: utf-8 -*-
from datetime import datetime

from odoo import http
from odoo.osv import expression

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_err, json_ok


class TeamV4CustomerController(http.Controller, TeamV4ApiMixin):

    def _current_territory_domain(self, env):
        """Customers whose sales territory lists the caller as Sales Officer.

        The customer field is res.partner.sale_territory_id. The employee
        field is the territories where sale.territory.so_employee_id is that
        employee (hr.employee.sale_territory_ids). Contacts are included when
        the commercial partner sits in one of those territories, which is
        the same check sale-order create uses.
        """
        if 'sale.territory' not in env:
            return []
        if 'sale_territory_id' not in env['res.partner']._fields:
            return []

        employee = env['hr.employee'].sudo().search(
            [('user_id', '=', env.user.id)], limit=1)
        if not employee:
            return expression.FALSE_DOMAIN

        territory_ids = env['sale.territory'].sudo().search([
            ('so_employee_id', '=', employee.id),
        ]).ids
        if not territory_ids:
            return expression.FALSE_DOMAIN

        return [
            '|',
            ('sale_territory_id', 'in', territory_ids),
            ('commercial_partner_id.sale_territory_id', 'in', territory_ids),
        ]

    @http.route('/api/v4/customer', type='json', auth='none', methods=['POST'], csrf=False)
    def customer_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/customer')
        if err:
            return err
        domain = [
            ('customer_rank', '>', 0),
            '|', ('company_id', '=', False),
            ('company_id', '=', env.user.company_id.id),
        ]
        customer = kw.get('customer')
        if customer:
            domain.append(('name', 'ilike', customer))
        domain = expression.AND([domain, self._current_territory_domain(env)])
        context = {'res_partner_search_mode': 'customer', 'show_address': 1, 'show_vat': True}
        fields_to_read = kw.get('fields_to_read') or ['id', 'name', 'property_product_pricelist']
        rows = env['res.partner'].with_context(**context).search_read(domain, fields=fields_to_read)
        return json_ok(rows)

    @http.route('/api/v4/customer_ftr_list', type='json', auth='none', methods=['POST'], csrf=False)
    def customer_ftr_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/customer_ftr_list')
        if err:
            return err
        ftr_val = str(kw.get('ftr_val') or '')
        recs = env['res.partner'].search(['|', ('name', 'ilike', ftr_val), ('mobile', 'ilike', ftr_val)])
        rows = []
        for rec in recs:
            rows.append({
                'id': rec.id,
                'name': rec.name,
                'mobile': rec.mobile,
                'email': rec.email or '',
                'address': '%s%s' % (rec.street or '', rec.street2 or ''),
            })
        return json_ok(rows)

    @http.route('/api/v4/customer/create', type='json', auth='none', methods=['POST'], csrf=False)
    def customer_create(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/customer/create')
        if err:
            return err
        name = kw.get('name')
        mobile = kw.get('mobile')
        if not name or not mobile:
            return json_err(400, 'name and mobile are required.')
        existing = env['res.partner'].search([('mobile', '=', mobile)], limit=1)
        if existing:
            return json_err(400, 'Customer already exists', [{'id': existing.id}])

        def _int(key):
            try:
                return int(kw.get(key))
            except (TypeError, ValueError):
                return None

        division_id = _int('division_id')
        district_id = _int('district_id')
        thana_id = _int('thana_id')
        postcode_id = _int('postcode_id')
        street2_parts = []
        if 'division' in env and division_id:
            div = env['division'].search([('id', '=', division_id)], limit=1)
            division_id = div.id if div else None
            if div:
                street2_parts.append('Div.- %s' % div.name)
        if 'district' in env and district_id:
            dis = env['district'].search([
                ('id', '=', district_id), ('division_id', '=', division_id),
            ], limit=1)
            district_id = dis.id if dis else None
            if dis:
                street2_parts.insert(0, 'Dist.- %s' % dis.name)
        if 'district.thana' in env and thana_id:
            tha = env['district.thana'].search([
                ('id', '=', thana_id), ('district_id', '=', district_id),
            ], limit=1)
            thana_id = tha.id if tha else None
            if tha:
                street2_parts.insert(0, 'Upazila/Thana- %s' % tha.name)
        if 'postcode' in env and postcode_id:
            post = env['postcode'].search([
                ('id', '=', postcode_id), ('thana_id', '=', thana_id),
            ], limit=1)
            postcode_id = post.id if post else None
            if post:
                street2_parts.insert(1 if thana_id else 0, 'P.O- %s' % post.name)

        country = env['res.country'].search([('code', '=', 'BD')], limit=1)
        pricelist = env['product.pricelist'].search([
            ('name', '=', 'Default Pricelist- BDT'),
        ], limit=1)
        vals = {
            'name': name,
            'mobile': mobile,
            'email': kw.get('email') or False,
            'type': 'contact',
            'is_company': False,
            'customer_rank': 1,
            'country_id': country.id if country else False,
            'street2': ', '.join(street2_parts) if street2_parts else False,
            'lang': 'en_US',
            'tz': 'Asia/Dhaka',
        }
        customer_type, type_err = self._customer_type_code(env, kw)
        if type_err:
            return type_err
        if customer_type:
            vals['mobile_customer_type'] = customer_type
        if 'is_from_mobile' in env['res.partner']._fields:
            vals['is_from_mobile'] = True
        if 'division_id' in env['res.partner']._fields:
            vals['division_id'] = division_id
            vals['district_id'] = district_id
            vals['thana_id'] = thana_id
            vals['postcode_id'] = postcode_id
        if pricelist:
            vals['property_product_pricelist'] = pricelist.id
        try:
            partner = env['res.partner'].create(vals)
        except Exception as exc:
            return json_err(402, 'Customer Creation Failed!', [self._exc_message(exc)])
        created = {'id': partner.id}
        if 'mobile_customer_type' in partner._fields:
            created['customer_type'] = partner.mobile_customer_type or ''
        return json_ok([created])

    def _customer_type_code(self, env, kw):
        """Map body customer_type onto res.partner.mobile_customer_type.

        Omitted means retail, the partner field default. An unknown value
        is rejected so create does not store a type the app did not send.
        """
        field = env['res.partner']._fields.get('mobile_customer_type')
        if not field:
            return None, None
        raw = kw.get('customer_type')
        if raw in (None, False, ''):
            return 'retail', None
        code = str(raw).strip()
        allowed = [key for key, _label in field._description_selection(env)]
        if code not in allowed:
            return None, json_err(
                400,
                'customer_type is not a valid Type.',
                ['customer_type'],
            )
        return code, None


class TeamV4GeoController(http.Controller, TeamV4ApiMixin):

    def _geo_list(self, kw, route, model, domain=None):
        env, claims, err = self._auth(kw, route)
        if err:
            return err
        missing = self._need_model(env, model)
        if missing:
            return missing
        recs = env[model].search(domain or [], order='name asc')
        return json_ok([{'id': rec.id, 'name': rec.name} for rec in recs])

    @http.route('/api/v4/division_list', type='json', auth='none', methods=['POST'], csrf=False)
    def division_list(self, **kw):
        return self._geo_list(kw, '/api/v4/division_list', 'division')

    @http.route('/api/v4/district_list', type='json', auth='none', methods=['POST'], csrf=False)
    def district_list(self, **kw):
        try:
            division_id = int(kw.get('division_id'))
        except (TypeError, ValueError):
            division_id = 0
        return self._geo_list(
            kw, '/api/v4/district_list', 'district',
            [('division_id', '=', division_id)],
        )

    @http.route('/api/v4/thana_list', type='json', auth='none', methods=['POST'], csrf=False)
    def thana_list(self, **kw):
        try:
            district_id = int(kw.get('district_id'))
        except (TypeError, ValueError):
            district_id = 0
        return self._geo_list(
            kw, '/api/v4/thana_list', 'district.thana',
            [('district_id', '=', district_id)],
        )

    @http.route('/api/v4/postcode_list', type='json', auth='none', methods=['POST'], csrf=False)
    def postcode_list(self, **kw):
        try:
            thana_id = int(kw.get('thana_id'))
        except (TypeError, ValueError):
            thana_id = 0
        return self._geo_list(
            kw, '/api/v4/postcode_list', 'postcode',
            [('thana_id', '=', thana_id)],
        )

    @http.route('/api/v4/shop_list', type='json', auth='none', methods=['POST'], csrf=False)
    def shop_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/shop_list')
        if err:
            return err
        domain = [('usage', '=', 'internal')]
        if 'state' in env['stock.location']._fields:
            domain.append(('state', '=', 'done'))
        recs = env['stock.location'].search(domain, order='name')
        rows = []
        for rec in recs:
            rows.append({
                'id': rec.id,
                'name': rec.name or None,
                'store_address': rec.store_address if 'store_address' in rec._fields else None,
                'mobile': rec.mobile if 'mobile' in rec._fields else None,
                'email': rec.email if 'email' in rec._fields else None,
            })
        return json_ok(rows)

    @http.route('/api/v4/account/payment/term', type='json', auth='none', methods=['POST'], csrf=False)
    def payment_term(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/account/payment/term')
        if err:
            return err
        domain = [
            '&', ('active', '=', True),
            '|', ('company_id', '=', False),
            ('company_id', '=', env.user.company_id.id),
        ]
        fields_to_read = kw.get('fields_to_read') or ['id', 'name']
        try:
            rows = env['account.payment.term'].search_read(domain, fields=fields_to_read)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rows)

    @http.route('/api/v4/stock/location', type='json', auth='none', methods=['POST'], csrf=False)
    def stock_location(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/stock/location')
        if err:
            return err
        domain = [('active', '=', True), ('usage', '=', 'internal')]
        if 'state' in env['stock.location']._fields:
            domain.append(('state', '=', 'done'))
        fields_to_read = kw.get('fields_to_read') or ['id', 'name']
        try:
            rows = env['stock.location'].search_read(domain, fields=fields_to_read)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rows)
