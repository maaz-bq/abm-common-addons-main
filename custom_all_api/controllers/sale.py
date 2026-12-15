from datetime import datetime

import logging

from odoo import http
from odoo.http import request
import json

_logger = logging.getLogger(__name__)


class SaleController(http.Controller):
    @http.route('/api/v3/sale/order', type='json', auth="none", methods=['POST'], csrf=False)
    def get_sale_orders(self, **kw):
        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            
            email = kw.get('email')
            access_token = kw.get('access_token')

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

                return data

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:
                try:
                    customer = kw.get('customer')
                    date_from = kw.get('date_from')
                    date_to = kw.get('date_to')

                    if not date_from:
                        today = datetime.today()
                        date_from = today.replace(hour=0, minute=0, second=0, microsecond=0)
                        date_to = today.replace(hour=23, minute=59, second=59, microsecond=999999)

                    search_domain = [
                        ('date_order', '>=', date_from),
                        ('date_order', '<=', date_to)
                    ]

                    if customer:
                        search_domain.extend(['|', ('partner_id.name', 'ilike', customer), ('name', 'ilike', customer)])

                    fields_to_read = kw.get('fields_to_read')
                    if not fields_to_read:
                        fields_to_read = ["id", "name", "partner_id", "date_order", "state", "user_id"]

                    sale_order_recs = request.env['sale.order'].with_user(employee.user_id).search_read(search_domain, fields=fields_to_read)

                    data = {
                        'status': 200,
                        'response': sale_order_recs,
                        'message': 'Success'
                    }

                except Exception as e:
                    message = str(e).split(",")[0].strip("('") or str(e)
                    data = {
                        'status': 500,
                        'response': [str(e)],
                        'message': message
                    }

                    return data
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/sale/order/<int:order_id>', type='json', auth="none", methods=['POST'], csrf=False)
    def get_sale_order_details(self, **kw):
        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            
            email = kw.get('email')
            access_token = kw.get('access_token')

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

                return data

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:
                try:
                    order_id = kw.get('order_id')

                    search_domain = [('id', '=', order_id)]

                    sale_order = request.env['sale.order'].with_user(employee.user_id).search(search_domain)

                    sale_order.action_check_availability()

                    sale_order_rec = [{
                        'order_id': [sale_order.id, sale_order.name],
                        'partner_id': [sale_order.partner_id.id, sale_order.partner_id.name],
                        'date_order': sale_order.date_order,
                        'state': sale_order.state,
                        'user_id': [sale_order.user_id.id, sale_order.user_id.name],
                        'amount_total': sale_order.amount_total,
                        'payment_term_id': sale_order.payment_term_id.id,
                        'order_line': [
                            {
                                'product_id': [line.product_id.id, line.product_id.name],
                                'product_uom_qty': line.product_uom_qty,
                                'product_uom_id': [line.product_uom.id, line.product_uom.name],
                                'price_unit': line.price_unit,
                                'price_total': line.price_total,
                                'available_stock': line.available_stock,
                            } for line in sale_order.order_line
                        ],
                    }]

                    data = {
                        'status': 200,
                        'response': sale_order_rec,
                        'message': 'Success'
                    }

                except Exception as e:
                    message = str(e).split(",")[0].strip("('") or str(e)
                    data = {
                        'status': 500,
                        'response': [str(e)],
                        'message': message
                    }

                    return data
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/sale/order/create', type='json', auth="none", methods=['POST'], csrf=False)
    def create_sale_orders(self, **kw):
        if request.httprequest.method == 'POST':
            emp_obj = request.env['hr.employee'].sudo()
            
            email = kw.get('email')
            access_token = kw.get('access_token')

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }

                return data

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:
                try:
                    sale_order_data = {
                        'partner_id': kw.get('partner_id'),
                        'date_order': kw.get('date_order'),
                        'team_id': kw.get('team_id'),
                        'pricelist_id': kw.get('pricelist_id'),
                        'partner_invoice_id': kw.get('partner_invoice_id'),
                        'partner_shipping_id': kw.get('partner_shipping_id'),
                        'shop_id': kw.get('shop_id'),
                        'payment_term_id': kw.get('payment_term_id'),
                        'order_line': kw.get('order_line')
                    }

                    missing_fields = [field for field, field_name in sale_order_data.items() if not kw.get(field)]
                    
                    if missing_fields:
                        data = {
                            'status': 400,
                            'response': [f"Missing required fields: {', '.join(missing_fields)}."],
                            'message': f"Missing required fields: {', '.join(missing_fields)}."
                        }

                        return data

                    if kw.get('delivery_address'):
                        sale_order_data['delivery_address'] = kw.get('delivery_address')
                    
                    partner = request.env['res.partner'].sudo().browse(sale_order_data['partner_id'])
                    if not partner.exists():
                        data = {
                            'status': 404,
                            'response': ['Invalid Customer.'],
                            'message': 'Invalid Customer.'
                        }

                        return data

                    order = request.env['sale.order'].with_user(employee.user_id).create({
                        'user_id': employee.user_id.id,
                        'company_id': employee.user_id.company_id.id,
                        'partner_id': sale_order_data['partner_id'],
                        'marketing_team_lead_id': partner.marketing_team_lead_id.id or False,
                        'sales_representative_id': partner.sales_representative_id.id or False,
                        'date_order': datetime.strptime(sale_order_data['date_order'], "%Y-%m-%d"),
                        'team_id': sale_order_data['team_id'],
                        'pricelist_id': sale_order_data['pricelist_id'],
                        'partner_invoice_id': sale_order_data['partner_invoice_id'],
                        'partner_shipping_id': sale_order_data['partner_shipping_id'],
                        'shop_id': sale_order_data['shop_id'],
                        'payment_term_id': sale_order_data['payment_term_id'],
                        'delivery_address': sale_order_data.get('delivery_address', ''),
                        'order_line': [(0, 0, {
                            'product_id': line['product_id'],
                            'product_uom_qty': line['product_uom_qty'],
                            'price_unit': line['unit_price'],
                        }) for line in sale_order_data['order_line']]
                    })

                    order.action_check_availability()

                    data = {
                        'status': 201,
                        'response': [{
                            "id": order.id,
                            "name": order.name,
                            "partner_id": [
                                order.partner_id.id,
                                order.partner_id.name
                            ],
                            "date_order": order.date_order,
                            "state": order.state,
                            "user_id": [
                                order.user_id.id,
                                order.user_id.name
                            ]
                        }],
                        'message': f'Sale Order {order.name} created.'
                    }

                    return data

                except Exception as e:
                    message = str(e).split(",")[0].strip("('") or str(e)
                    data = {
                        'status': 500,
                        'response': [str(e)],
                        'message': message
                    }

                    return data
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return data

    @http.route('/api/v3/sale/order/note', type='json', auth="none", methods=['POST'], csrf=False)
    def create_sale_order_note(self, **kw):
        if request.httprequest.method != 'POST':
            return {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        email = kw.get('email')
        access_token = kw.get('access_token')

        if not email or not access_token:
            return {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized'
            }

        emp_obj = request.env['hr.employee'].sudo()
        employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

        if not employee:
            return {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized'
            }

        order_id = kw.get('order_id')
        note = kw.get('note')

        if not order_id or not note:
            return {
                'status': 400,
                'response': ['Missing required fields: order_id, note.'],
                'message': 'Missing required fields: order_id, note.'
            }

        try:
            sale_order = request.env['sale.order'].with_user(employee.user_id).browse(int(order_id))
            if not sale_order.exists():
                return {
                    'status': 404,
                    'response': ['Invalid Order ID.'],
                    'message': 'Invalid Order ID.'
                }

            message = sale_order.message_post(body=note, subtype='mail.mt_note')

            return {
                'status': 201,
                'response': [{
                    'order_id': sale_order.id,
                    'order_name': sale_order.name,
                    'message_id': message.id,
                }],
                'message': 'Log note created.'
            }
        except Exception as e:
            message = str(e).split(",")[0].strip("('") or str(e)
            return {
                'status': 500,
                'response': [str(e)],
                'message': message
            }

    # @http.route('/api/v3/sale/order/cancel/<int:order_id>', type='json', auth="none", methods=['POST'], csrf=False)
    # def cancel_sale_orders(self, **kw):
    #     if request.httprequest.method == 'POST':
    #         emp_obj = request.env['hr.employee'].sudo()
            
    #         email = kw.get('email')
    #         access_token = kw.get('access_token')

    #         if not email or not access_token:
    #             data = {
    #                 'status': 401,
    #                 'response': ['Invalid Authorization!'],
    #                 'message': 'Unauthorized'
    #             }

    #             return data

    #         employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

    #         if employee:
    #             try:
    #                 order_id = kw.get('order_id')

    #                 if order_id is None:
    #                     data = {
    #                         'status': 400,
    #                         'response': ['Invalid Order ID'],
    #                         'message': 'Invalid'
    #                     }

    #                     return data

    #                 search_domains = [('id', '=', order_id), ('state', 'in', ['draft', 'sent'])]

    #                 sale_order_rec = request.env['sale.order'].with_user(employee.user_id).search(search_domains)

    #                 if not sale_order_rec.exists():
    #                     data = {
    #                         'status': 400,
    #                         'response': ['Sale Order is not found or can not be Canceled from the app. Please try from ERP.'],
    #                         'message': 'Invalid'
    #                     }

    #                     return data

    #                 sale_order_rec.action_cancel()

    #                 data = {
    #                     'status': 200,
    #                     'response': [],
    #                     'message': 'Success'
    #                 }

    #             except Exception as e:
    #                 message = str(e).split(",")[0].strip("('") or str(e)
    #                 data = {
    #                     'status': 500,
    #                     'response': [str(e)],
    #                     'message': message
    #                 }

    #                 return data
    #         else:
    #             data = {
    #                 'status': 401,
    #                 'response': ['Invalid Authorization!'],
    #                 'message': 'Unauthorized'
    #             }
    #     else:
    #         data = {
    #             'status': 405,
    #             'response': ['Method Not Allowed'],
    #             'message': 'Method Not Allowed'
    #         }

    #     return data

    # @http.route('/api/v3/sale/order/confirm/<int:order_id>', type='json', auth="none", methods=['POST'], csrf=False)
    # def confirm_sale_orders(self, **kw):
    #     if request.httprequest.method == 'POST':
    #         emp_obj = request.env['hr.employee'].sudo()
            
    #         email = kw.get('email')
    #         access_token = kw.get('access_token')

    #         if not email or not access_token:
    #             data = {
    #                 'status': 401,
    #                 'response': ['Invalid Authorization!'],
    #                 'message': 'Unauthorized'
    #             }

    #             return data

    #         employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

    #         if employee:
    #             try:
    #                 order_id = kw.get('order_id')

    #                 if order_id is None:
    #                     data = {
    #                         'status': 400,
    #                         'response': ['Invalid Order ID'],
    #                         'message': 'Invalid'
    #                     }

    #                     return data

    #                 search_domains = [('id', '=', order_id), ('state', 'in', ['draft', 'sent'])]

    #                 sale_order_rec = request.env['sale.order'].with_user(employee.user_id).search(search_domains)

    #                 if not sale_order_rec.exists():
    #                     data = {
    #                         'status': 400,
    #                         'response': ['Invalid Order ID'],
    #                         'message': 'Invalid'
    #                     }

    #                     return data

    #                 # CHECK PRODUCT AVAILABILITY BEFORE CONFIRMING
    #                 sale_order_rec.action_check_availability()
                    
    #                 check_availability_warning = request.env['custom.common.settings'].search([('key', '=', 'hide_check_availability_warning'), ('value', '=', True)])

    #                 for rec in sale_order_rec.order_line:
    #                     if rec.product_id.type != 'service':
    #                         if rec.product_uom_qty < 0:
    #                             data = {
    #                                 'status': 500,
    #                                 'response': [f"{rec.product_id.name} quantity must be greater than 0."],
    #                                 'message': f"{rec.product_id.name} quantity must be greater than 0."
    #                             }

    #                             return data

    #                         if rec.product_uom_qty > rec.available_stock and not check_availability_warning:
    #                             data = {
    #                                 'status': 500,
    #                                 'response': ['Given quantity is more than available quantity.'],
    #                                 'message': 'Given quantity is more than available quantity.'
    #                             }

    #                             return data

    #                 sale_order_rec.action_confirm()

    #                 data = {
    #                     'status': 200,
    #                     'response': [],
    #                     'message': 'Success'
    #                 }

    #             except Exception as e:
    #                 message = str(e).split(",")[0].strip("('") or str(e)
    #                 data = {
    #                     'status': 500,
    #                     'response': [str(e)],
    #                     'message': message
    #                 }

    #                 return data
    #         else:
    #             data = {
    #                 'status': 401,
    #                 'response': ['Invalid Authorization!'],
    #                 'message': 'Unauthorized'
    #             }
    #     else:
    #         data = {
    #             'status': 405,
    #             'response': ['Method Not Allowed'],
    #             'message': 'Method Not Allowed'
    #         }

    #     return data

    @http.route('/api/v3/sale/order/pdf/<int:order_id>', auth="none", methods=['GET'], csrf=False)
    def get_sale_order_pdf(self, **kw):
        if request.httprequest.method == 'GET':
            emp_obj = request.env['hr.employee'].sudo()

            header_string = ''

            headers = request.httprequest.headers.environ
            for key, value in headers.items():
                _logger.info(f"{key}: {value}")
                header_string += f"{key}: {value} \n "

            
            email = headers.get('HTTP_EMAIL') or kw.get('email')
            access_token = headers.get('HTTP_AUTHORIZATION') or kw.get('access_token')

            if not email or not access_token:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized',
                    'header_string': header_string
                }

                return request.make_response(json.dumps(data))

            employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

            if employee:
                try:
                    order_id = kw.get('order_id')

                    if order_id is None:
                        data = {
                            'status': 400,
                            'response': ['Invalid Order ID'],
                            'message': 'Invalid'
                        }

                        return request.make_response(json.dumps(data))

                    search_domains = [('id', '=', order_id)]

                    sale_order_rec = request.env['sale.order'].with_user(employee.user_id).search(search_domains)

                    if not sale_order_rec.exists():
                        data = {
                            'status': 400,
                            'response': ['Invalid Order ID'],
                            'message': 'Invalid'
                        }

                        return request.make_response(json.dumps(data))

                    sale_order_pdf = request.env.ref('sale.action_report_saleorder').with_user(employee.user_id).render_qweb_pdf([sale_order_rec.id])[0]

                    pdf_http_headers = [('Content-Type', 'application/pdf'), ('Content-Length', len(sale_order_pdf))]

                    return request.make_response(sale_order_pdf, headers=pdf_http_headers)

                except Exception as e:
                    message = str(e).split(",")[0].strip("('") or str(e)
                    data = {
                        'status': 500,
                        'response': [str(e)],
                        'message': message
                    }

                    return request.make_response(json.dumps(data))
            else:
                data = {
                    'status': 401,
                    'response': ['Invalid Authorization!'],
                    'message': 'Unauthorized'
                }
        else:
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

        return request.make_response(json.dumps(data))

    @http.route('/api/v3/sale/order/temp', type='json', auth="none", methods=['POST'], csrf=False)
    def create_temp_sale_order(self, **kw):

        if request.httprequest.method != 'POST':
            data = {
                'status': 405,
                'response': ['Method Not Allowed'],
                'message': 'Method Not Allowed'
            }

            return data

        email = kw.get('email')
        access_token = kw.get('access_token')

        if not email or not access_token:
            data = {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized'
            }

            return data

        emp_obj = request.env['hr.employee'].sudo()
        employee = emp_obj.search([('work_email', '=', email), ('access_token', '=', access_token)], limit=1)

        if not employee:
            data = {
                'status': 401,
                'response': ['Invalid Authorization!'],
                'message': 'Unauthorized'
            }

            return data
        
        partner_id = kw.get('partner_id')
        date_order = kw.get('date_order')
        order_line = kw.get('order_line')

        if not partner_id or not date_order or not order_line:
            data = {
                'status': 400,
                'response': ['Invalid Request!'],
                'message': 'Invalid'
            }

            return data
        
        if not isinstance(order_line, list):
            data = {
                'status': 400,
                'response': ['Invalid Request!'],
                'message': 'Invalid'
            }

            return data

        order_line_commands = [
            (0, 0, {'product_id': line['product_id'], 'product_uom_qty': line.get('product_uom_qty', 1.0)})
            for line in order_line
        ]

        partner = request.env['res.partner'].with_user(employee.user_id).search_read([('id', '=', partner_id)], ['property_product_pricelist'], limit=1)

        if not partner:
            data = {
                'status': 400,
                'response': ['Invalid Partner!'],
                'message': 'Invalid'
            }

            return data
        
        try:
            temp_order = request.env['sale.order'].with_user(employee.user_id).new({
                'partner_id': partner_id,
                'pricelist_id': partner[0]['property_product_pricelist'][0],
                'date_order': date_order,
                'order_line': order_line_commands,
            })

            # Trigger the same logic as the web: compute price_unit from pricelist
            for line in temp_order.order_line:
                if line.product_id:
                    line.sudo().product_id_change()

            # Prepare response data
            response = {
                'partner_id': [temp_order.partner_id.id, temp_order.partner_id.name],
                'date_order': (temp_order.date_order and str(temp_order.date_order)[:10]) or date_order,
                'pricelist_id': [temp_order.pricelist_id.id, temp_order.pricelist_id.name],
                'amount_total': temp_order.amount_total,
                'team_id': [temp_order.team_id.id, temp_order.team_id.name],
                'order_line': [
                    {
                        'product_id': [line.product_id.id, line.product_id.name],
                        'product_uom': [line.product_uom.id, line.product_uom.name],
                        'product_uom_qty': line.product_uom_qty,
                        'price_unit': line.price_unit,
                        'price_total': line.price_total,
                        'available_stock': line.available_stock,
                        'act_available_stock': line.act_available_stock,
                    }
                    for line in temp_order.order_line
                    if line.product_id
                ],
            }

            return {'status': 200, 'response': response, 'message': 'Success'}
        except Exception as e:
            message = str(e).split(",")[0].strip("('") or str(e)
            data = {
                'status': 500,
                'response': [str(e)],
                'message': message
            }

            return data
