# -*- coding: utf-8 -*-
from datetime import datetime, timedelta

from odoo import http

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_err, json_ok


class TeamV4TechnicianController(http.Controller, TeamV4ApiMixin):

    def _tech_employee(self, env):
        employee = self._employee(env)
        if not employee:
            return None
        if 'technician' in employee._fields and not employee.technician:
            return None
        return employee

    def _serialize_so(self, order, extra=None):
        partner = order.partner_id
        address = ''
        if partner.street:
            address += partner.street
        if partner.street2:
            address += ', ' + partner.street2
        if partner.city:
            address += ', ' + partner.city
        if partner.state_id:
            address += ', ' + partner.state_id.name
        if partner.zip:
            address += ', ' + partner.zip
        if partner.country_id:
            address += ', ' + partner.country_id.name
        rec = {
            'so_id': order.id,
            'order_no': order.name,
            'customer_name': partner.name,
            'customer_mobile': partner.mobile,
            'mobile': order.partner_mobile if 'partner_mobile' in order._fields else partner.mobile,
            'order_date': order.date_order,
            'warranty_expiry_date': (
                order.warranty_expiry_date if 'warranty_expiry_date' in order._fields else None
            ),
            'payment_type': order.payment_type if 'payment_type' in order._fields else None,
            'gdl_zone': order.gdl_zone.name if 'gdl_zone' in order._fields and order.gdl_zone else None,
            'reference_no': (
                order.reference_ss.name
                if 'reference_ss' in order._fields and order.reference_ss else None
            ),
            'order_status': order.state,
            'amount_untaxed': order.amount_untaxed,
            'amount_tax': order.amount_tax,
            'amount_total': order.amount_total,
            'address': address,
        }
        if extra:
            rec.update(extra)
        return rec

    @http.route('/api/v4/technician/so/list', type='json', auth='none', methods=['POST'], csrf=False)
    def so_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/technician/so/list')
        if err:
            return err
        if 'technician_name' not in env['sale.order']._fields:
            return json_err(501, 'Technician service orders are not available on this ERP.')
        technician = self._tech_employee(env)
        if not technician:
            return json_err(401, 'Unauthorized')
        orders = []
        for order in env['sale.order'].search([('technician_name', '=', technician.id)]):
            extra = {}
            if 'service_products' in order._fields:
                extra['service_products'] = {
                    'product_name': prod.name for prod in order.service_products.product
                } if order.service_products else {}
            orders.append(self._serialize_so(order, extra))
        return json_ok([{'orders': orders}])

    @http.route('/api/v4/technician/so/details', type='json', auth='none', methods=['POST'], csrf=False)
    def so_details(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/technician/so/details')
        if err:
            return err
        if 'technician_name' not in env['sale.order']._fields:
            return json_err(501, 'Technician service orders are not available on this ERP.')
        technician = self._tech_employee(env)
        if not technician:
            return json_err(401, 'Unauthorized')
        so_id = kw.get('so_id')
        order = env['sale.order'].search([
            ('technician_name', '=', technician.id),
            ('id', '=', so_id),
        ], limit=1)
        service_running = False
        if 'technician.service.order.location' in env:
            today = datetime.now().strftime('%Y-%m-%d')
            running = env['technician.service.order.location'].search([
                ('technician_id', '=', technician.id),
                ('date', '=', today),
                ('so_order_id', '=', so_id),
                ('status', '=', True),
            ], order='id desc', limit=1)
            service_running = bool(running)
        extra = {'service_running': service_running, 'order_line': []}
        rec = self._serialize_so(order, extra) if order else None
        if rec:
            rec['order_line'] = [{
                'product_name': line.product_id.name,
                'name': line.name,
                'price_unit': line.price_unit,
                'quantity': line.product_uom_qty,
                'price_subtotal': line.price_subtotal,
                'price_total': line.price_total,
            } for line in order.order_line]
            return json_ok([{'orders': [rec]}])
        return json_ok([{'orders': []}])

    @http.route('/api/v4/technician/so/start', type='json', auth='none', methods=['POST'], csrf=False)
    def so_start(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/technician/so/start')
        if err:
            return err
        if 'technician.service.order.location' not in env:
            return json_err(501, 'Technician service orders are not available on this ERP.')
        technician = self._tech_employee(env)
        if not technician:
            return json_err(401, 'Unauthorized')
        so_id = kw.get('so_id')
        so_address = kw.get('address')
        if not so_id or not so_address:
            return json_err(400, "Bad Request. Any of 'so_id/address' parameter is missing.")
        today = datetime.now().strftime('%Y-%m-%d')
        existing = env['technician.service.order.location'].search([
            ('technician_id', '=', technician.id),
            ('date', '=', today),
            ('so_order_id', '=', so_id),
        ], limit=1)
        if existing:
            return json_err(
                401,
                'Technician is already on the way for service on [%s]' % today,
            )
        dt_time = datetime.now()
        dt_time_str = datetime.now() + timedelta(hours=6)
        technician.write({
            'so_location_ids': [(0, 0, {
                'so_order_id': so_id,
                'so_start_address': so_address,
                'so_start_time': dt_time_str,
                'status': True,
                'date': today,
            })],
        })
        if kw.get('ss_no') and 'service.schedule' in env:
            service_rec = env['service.schedule'].search([('name', '=', kw.get('ss_no'))], limit=1)
            if service_rec:
                service_rec.write({'start_dtime': dt_time})
        return json_ok([], message='Technician is on the way for service.')

    @http.route('/api/v4/technician/so/end', type='json', auth='none', methods=['POST'], csrf=False)
    def so_end(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/technician/so/end')
        if err:
            return err
        if 'technician.service.order.location' not in env:
            return json_err(501, 'Technician service orders are not available on this ERP.')
        technician = self._tech_employee(env)
        if not technician:
            return json_err(401, 'Unauthorized')
        so_id = kw.get('so_id')
        so_address = kw.get('address')
        if not so_id or not so_address:
            return json_err(400, "Bad Request. Any of 'so_id/address' parameter is missing.")
        today = datetime.now().strftime('%Y-%m-%d')
        running = env['technician.service.order.location'].search([
            ('technician_id', '=', technician.id),
            ('date', '=', today),
            ('so_order_id', '=', so_id),
            ('status', '=', True),
        ], limit=1)
        if not running:
            return json_err(
                401,
                'Technician already provided the service today [%s]' % today,
            )
        dt_time = datetime.now()
        running.write({
            'so_end_address': so_address,
            'so_end_time': datetime.now() + timedelta(hours=6),
            'status': False,
        })
        if kw.get('ss_no') and 'service.schedule' in env:
            service_rec = env['service.schedule'].search([('name', '=', kw.get('ss_no'))], limit=1)
            if service_rec:
                service_rec.write({'end_dtime': dt_time})
        return json_ok([], message='Service is successfully done!')
