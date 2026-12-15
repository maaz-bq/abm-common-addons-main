# -*- coding: utf-8 -*-
import json
from datetime import datetime

from odoo import fields, http
from odoo.http import request

from odoo.addons.zi_team_bridge.controllers.v4_api import TeamV4ApiMixin, json_err, json_ok

_CONFIRMED_SO_STATES = (
    'sale',
    'done',
    'rsm_approved',
    'agm_approved',
    'approve1',
)


class TeamV4SaleController(http.Controller, TeamV4ApiMixin):

    def _http_json(self, payload):
        """JSON body with an HTTP status. PDF errors are not JSON-RPC."""
        body = json.dumps(payload).encode('utf-8')
        response = request.make_response(body, headers=[
            ('Content-Type', 'application/json'),
            ('Content-Length', len(body)),
        ])
        response.status_code = int(payload.get('status') or 500)
        return response

    def _line_available_stock(self, line):
        """On-hand stock for a line, computed without touching the record.

        sale.order.line.check_availability() assigns available_stock and
        act_available_stock, which are stored, so it writes. The approval
        rules in sale_approval_core block that write for a sales officer once
        the order leaves draft, so read routes must not call it.
        """
        if 'available_stock' not in line._fields:
            return None
        product = line.product_id
        if not product:
            return 0.0
        order = line.order_id
        shop = order.shop_id if 'shop_id' in order._fields else False
        if shop:
            product = product.with_context(location=shop.id)
        return product.qty_available

    @http.route('/api/v4/sale/order/today', type='json', auth='none', methods=['POST'], csrf=False)
    def sale_order_today(self, **kw):
        """Counts for Asia/Dhaka today: created by me, and created by me then confirmed today."""
        env, claims, err = self._auth(kw, '/api/v4/sale/order/today')
        if err:
            return err
        missing = self._need_model(env, 'sale.order')
        if missing:
            return missing
        today = self._dhaka_today()
        start_utc, end_utc = self._dhaka_today_utc_bounds()
        uid = env.user.id
        Order = env['sale.order']
        created_domain = [
            ('create_uid', '=', uid),
            ('create_date', '>=', fields.Datetime.to_string(start_utc)),
            ('create_date', '<', fields.Datetime.to_string(end_utc)),
        ]
        # On confirm, Odoo sets date_order to the confirmation datetime.
        confirmed_states = [
            state for state in _CONFIRMED_SO_STATES
            if state in dict(Order._fields['state'].selection)
        ]
        if not confirmed_states:
            confirmed_states = ['sale', 'done']
        confirmed_domain = [
            ('create_uid', '=', uid),
            ('state', 'in', confirmed_states),
            ('date_order', '>=', fields.Datetime.to_string(start_utc)),
            ('date_order', '<', fields.Datetime.to_string(end_utc)),
        ]
        try:
            created_count = Order.search_count(created_domain)
            confirmed_count = Order.search_count(confirmed_domain)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok({
            'date': str(today),
            'timezone': self._dhaka_tz_name(),
            'created_count': created_count,
            'confirmed_count': confirmed_count,
        })

    @http.route('/api/v4/sale/order', type='json', auth='none', methods=['POST'], csrf=False)
    def sale_order_list(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/sale/order')
        if err:
            return err
        customer = kw.get('customer')
        date_from = kw.get('date_from')
        date_to = kw.get('date_to')
        if not date_from:
            today = datetime.today()
            date_from = today.replace(hour=0, minute=0, second=0, microsecond=0)
            date_to = today.replace(hour=23, minute=59, second=59, microsecond=999999)
        domain = [('date_order', '>=', date_from), ('date_order', '<=', date_to)]
        if customer:
            domain.extend(['|', ('partner_id.name', 'ilike', customer), ('name', 'ilike', customer)])
        fields_to_read = kw.get('fields_to_read') or [
            'id', 'name', 'partner_id', 'date_order', 'state', 'user_id',
        ]
        try:
            rows = env['sale.order'].search_read(domain, fields=fields_to_read)
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rows)

    @http.route('/api/v4/sale/order/<int:order_id>', type='json', auth='none', methods=['POST'], csrf=False)
    def sale_order_detail(self, order_id=None, **kw):
        env, claims, err = self._auth(kw, '/api/v4/sale/order/<id>')
        if err:
            return err
        order_id = order_id or kw.get('order_id')
        order = env['sale.order'].search([('id', '=', order_id)])
        if not order:
            return json_err(404, 'Invalid Order ID.')
        try:
            rec = [{
                'order_id': [order.id, order.name],
                'partner_id': [order.partner_id.id, order.partner_id.name],
                'date_order': order.date_order,
                'state': order.state,
                'user_id': [order.user_id.id, order.user_id.name],
                'amount_total': order.amount_total,
                'payment_term_id': order.payment_term_id.id,
                'order_line': [{
                    'product_id': [line.product_id.id, line.product_id.name],
                    'product_uom_qty': line.product_uom_qty,
                    'product_uom_id': [line.product_uom.id, line.product_uom.name],
                    'price_unit': line.price_unit,
                    'price_total': line.price_total,
                    'available_stock': self._line_available_stock(line),
                } for line in order.order_line],
            }]
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(rec)

    @http.route('/api/v4/sale/order/create', type='json', auth='none', methods=['POST'], csrf=False)
    def sale_order_create(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/sale/order/create')
        if err:
            return err
        required = [
            'partner_id', 'date_order', 'team_id', 'pricelist_id',
            'partner_invoice_id', 'partner_shipping_id', 'shop_id',
            'payment_term_id', 'order_line',
        ]
        missing = [name for name in required if not kw.get(name)]
        if missing:
            msg = 'Missing required fields: %s.' % ', '.join(missing)
            return json_err(400, msg, [msg])
        partner = env['res.partner'].browse(kw.get('partner_id'))
        if not partner.exists():
            return json_err(404, 'Invalid Customer.')
        try:
            order = env['sale.order'].create({
                'user_id': env.user.id,
                'company_id': env.user.company_id.id,
                'partner_id': kw.get('partner_id'),
                'marketing_team_lead_id': (
                    partner.marketing_team_lead_id.id
                    if 'marketing_team_lead_id' in partner._fields else False
                ),
                'sales_representative_id': (
                    partner.sales_representative_id.id
                    if 'sales_representative_id' in partner._fields else False
                ),
                'date_order': datetime.strptime(kw.get('date_order'), '%Y-%m-%d'),
                'team_id': kw.get('team_id'),
                'pricelist_id': kw.get('pricelist_id'),
                'partner_invoice_id': kw.get('partner_invoice_id'),
                'partner_shipping_id': kw.get('partner_shipping_id'),
                'shop_id': kw.get('shop_id'),
                'payment_term_id': kw.get('payment_term_id'),
                'delivery_address': kw.get('delivery_address') or '',
                'order_line': [(0, 0, {
                    'product_id': line['product_id'],
                    'product_uom_qty': line['product_uom_qty'],
                    'price_unit': line.get('unit_price') or line.get('price_unit'),
                }) for line in kw.get('order_line')],
            })
            if hasattr(order, 'action_check_availability'):
                order.action_check_availability()
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok([{
            'id': order.id,
            'name': order.name,
            'partner_id': [order.partner_id.id, order.partner_id.name],
            'date_order': order.date_order,
            'state': order.state,
            'user_id': [order.user_id.id, order.user_id.name],
        }], message='Sale Order %s created.' % order.name, status=201)

    @http.route('/api/v4/sale/order/temp', type='json', auth='none', methods=['POST'], csrf=False)
    def sale_order_temp(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/sale/order/temp')
        if err:
            return err
        partner_id = kw.get('partner_id')
        date_order = kw.get('date_order')
        order_line = kw.get('order_line')
        if not partner_id or not date_order or not isinstance(order_line, list):
            return json_err(400, 'Invalid Request!')
        partner = env['res.partner'].search_read(
            [('id', '=', partner_id)], ['property_product_pricelist'], limit=1)
        if not partner:
            return json_err(400, 'Invalid Partner!')
        commands = [
            (0, 0, {
                'product_id': line['product_id'],
                'product_uom_qty': line.get('product_uom_qty', 1.0),
            })
            for line in order_line
        ]
        try:
            temp = env['sale.order'].new({
                'partner_id': partner_id,
                'pricelist_id': partner[0]['property_product_pricelist'][0],
                'date_order': date_order,
                'order_line': commands,
            })
            for line in temp.order_line:
                if line.product_id and hasattr(line, 'product_id_change'):
                    line.product_id_change()
            response = {
                'partner_id': [temp.partner_id.id, temp.partner_id.name],
                'date_order': (temp.date_order and str(temp.date_order)[:10]) or date_order,
                'pricelist_id': [temp.pricelist_id.id, temp.pricelist_id.name],
                'amount_total': temp.amount_total,
                'team_id': [temp.team_id.id, temp.team_id.name] if temp.team_id else [False, ''],
                'order_line': [{
                    'product_id': [line.product_id.id, line.product_id.name],
                    'product_uom': [line.product_uom.id, line.product_uom.name],
                    'product_uom_qty': line.product_uom_qty,
                    'price_unit': line.price_unit,
                    'price_total': line.price_total,
                    'available_stock': line.available_stock if 'available_stock' in line._fields else None,
                    'act_available_stock': (
                        line.act_available_stock if 'act_available_stock' in line._fields else None
                    ),
                } for line in temp.order_line if line.product_id],
            }
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok(response)

    @http.route('/api/v4/sale/order/note', type='json', auth='none', methods=['POST'], csrf=False)
    def sale_order_note(self, **kw):
        env, claims, err = self._auth(kw, '/api/v4/sale/order/note')
        if err:
            return err
        order_id = kw.get('order_id')
        note = kw.get('note')
        if not order_id or not note:
            return json_err(400, 'Missing required fields: order_id, note.')
        order = env['sale.order'].browse(int(order_id))
        if not order.exists():
            return json_err(404, 'Invalid Order ID.')
        try:
            message = order.message_post(body=note, subtype='mail.mt_note')
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok([{
            'order_id': order.id,
            'order_name': order.name,
            'message_id': message.id,
        }], message='Log note created.', status=201)

    @http.route('/api/v4/sale/order/confirm/<int:order_id>', type='json', auth='none', methods=['POST'], csrf=False)
    def sale_order_confirm(self, order_id=None, **kw):
        env, claims, err = self._auth(kw, '/api/v4/sale/order/confirm')
        if err:
            return err
        order_id = order_id or kw.get('order_id')
        if order_id is None:
            return json_err(400, 'Invalid Order ID')
        order = env['sale.order'].search([('id', '=', order_id), ('state', 'in', ['draft', 'sent'])])
        if not order:
            return json_err(400, 'Invalid Order ID')
        try:
            if hasattr(order, 'action_check_availability'):
                order.action_check_availability()
            hide_warning = False
            if 'custom.common.settings' in env:
                hide_warning = bool(env['custom.common.settings'].search([
                    ('key', '=', 'hide_check_availability_warning'),
                    ('value', '=', True),
                ], limit=1))
            for rec in order.order_line:
                if rec.product_id.type != 'service':
                    if rec.product_uom_qty < 0:
                        msg = '%s quantity must be greater than 0.' % rec.product_id.name
                        return json_err(500, msg, [msg])
                    if (
                        'available_stock' in rec._fields
                        and rec.product_uom_qty > rec.available_stock
                        and not hide_warning
                    ):
                        return json_err(
                            500,
                            'Given quantity is more than available quantity.',
                        )
            order.action_confirm()
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok([])

    @http.route('/api/v4/sale/order/cancel/<int:order_id>', type='json', auth='none', methods=['POST'], csrf=False)
    def sale_order_cancel(self, order_id=None, **kw):
        env, claims, err = self._auth(kw, '/api/v4/sale/order/cancel')
        if err:
            return err
        order_id = order_id or kw.get('order_id')
        if order_id is None:
            return json_err(400, 'Invalid Order ID')
        order = env['sale.order'].search([('id', '=', order_id), ('state', 'in', ['draft', 'sent'])])
        if not order:
            return json_err(
                400,
                'Sale Order is not found or can not be Canceled from the app. Please try from ERP.',
            )
        try:
            order.action_cancel()
        except Exception as exc:
            return json_err(500, self._exc_message(exc), [str(exc)])
        return json_ok([])

    @http.route(
        '/api/v4/sale/order/pdf/<int:order_id>',
        type='http', auth='none', methods=['GET'], csrf=False,
    )
    def sale_order_pdf(self, order_id=None, **kw):
        """Download the quotation / sale order PDF.

        GET, not JSON-RPC. Auth matches the other v4 routes: Bearer S2S token
        and user_id (query string, because GET has no JSON body). Success is
        raw application/pdf. Errors are JSON with the HTTP status set.
        """
        env, claims, err = self._auth(kw, '/api/v4/sale/order/pdf')
        if err:
            return self._http_json(err)
        order_id = order_id or kw.get('order_id')
        if order_id is None:
            return self._http_json(json_err(400, 'Invalid Order ID'))
        order = env['sale.order'].search([('id', '=', order_id)])
        if not order:
            return self._http_json(json_err(404, 'Invalid Order ID.'))
        try:
            pdf = env.ref('sale.action_report_saleorder').render_qweb_pdf([order.id])[0]
            if not isinstance(pdf, bytes):
                pdf = pdf.encode('utf-8')
        except Exception as exc:
            return self._http_json(json_err(500, self._exc_message(exc), [str(exc)]))
        filename = (order.name or str(order.id)).replace('\\', '').replace('"', '')
        filename = filename.replace('\n', '').replace('\r', '')
        headers = [
            ('Content-Type', 'application/pdf'),
            ('Content-Length', len(pdf)),
            ('Content-Disposition', 'attachment; filename="%s.pdf"' % filename),
        ]
        return request.make_response(pdf, headers=headers)
